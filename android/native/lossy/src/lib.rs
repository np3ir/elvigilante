//! A FLAC, .m4a or .mp3 to MP3 at 320 kbps with LAME, or to the 16-bit WAV that Android's own AAC encoder takes.
//! What is over 48 kHz comes down within its own family. No tags. One function, called from lossy.py.
use std::ffi::{c_char, c_int, CStr};
use std::fs::File;
use std::io::{BufWriter, Seek, SeekFrom, Write};
use std::panic::{catch_unwind, AssertUnwindSafe};

use mp3lame_sys as lame;
use symphonia::core::audio::SampleBuffer;
use symphonia::core::codecs::{DecoderOptions, CODEC_TYPE_NULL};
use symphonia::core::errors::Error;
use symphonia::core::formats::FormatOptions;
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::MetadataOptions;
use symphonia::core::probe::Hint;

type Outcome<T> = Result<T, String>;

fn text(e: impl std::fmt::Display) -> String {
    e.to_string()
}

/// Takes one sample of every `step`, after removing what the lower rate cannot carry.
struct Decimator {
    step: usize,
    taps: Vec<f64>,
    waiting: Vec<Vec<f64>>,  // per channel, from the first sample the next result needs
}

impl Decimator {
    fn new(step: usize, channels: usize) -> Self {
        // Flat to 0.91 of the new half rate (20 kHz of 22.05) and 110 dB down where it ends: a Kaiser window.
        let half = 80 * step;
        let (beta, cut) = (0.1102 * (110.0 - 8.7), 0.955 / step as f64);
        let window = |x: f64| bessel(beta * (1.0 - x * x).max(0.0).sqrt()) / bessel(beta);
        let mut taps: Vec<f64> = (0..=2 * half).map(|n| {
            let t = n as f64 - half as f64;
            let sinc = if t == 0.0 { 1.0 } else { let a = std::f64::consts::PI * cut * t; a.sin() / a };
            sinc * window(t / half as f64)
        }).collect();
        let sum: f64 = taps.iter().sum();
        taps.iter_mut().for_each(|t| *t /= sum);
        // Silence before the music, so the first result falls on its first sample.
        Self { step, taps, waiting: vec![vec![0.0; half]; channels] }
    }

    fn take(&mut self, music: &[Vec<f64>]) -> Vec<Vec<f64>> {
        let (step, taps) = (self.step, &self.taps);
        self.waiting.iter_mut().zip(music).map(|(waiting, new)| {
            waiting.extend_from_slice(new);
            let count = if waiting.len() < taps.len() { 0 } else { (waiting.len() - taps.len()) / step + 1 };
            let out = (0..count).map(|n| dot(&waiting[n * step..n * step + taps.len()], taps)).collect();
            waiting.drain(..count * step);
            out
        }).collect()
    }

    /// Silence after the music, for the results that still look past its end.
    fn rest(&mut self) -> Vec<Vec<f64>> {
        let silence = vec![vec![0.0; self.taps.len() / 2]; self.waiting.len()];
        self.take(&silence)
    }
}

/// Eight sums at a time, which the compiler turns into vector instructions.
fn dot(samples: &[f64], taps: &[f64]) -> f64 {
    let mut sums = [0.0; 8];
    let (a, b) = (samples.chunks_exact(8), taps.chunks_exact(8));
    let rest: f64 = a.remainder().iter().zip(b.remainder()).map(|(s, t)| s * t).sum();
    for (a, b) in a.zip(b) {
        for i in 0..8 {
            sums[i] += a[i] * b[i];
        }
    }
    sums.iter().sum::<f64>() + rest
}

fn bessel(x: f64) -> f64 {
    let (mut sum, mut term, mut n) = (1.0, 1.0, 1.0);
    while term > sum * 1e-12 {
        term *= (x / (2.0 * n)).powi(2);
        sum += term;
        n += 1.0;
    }
    sum
}

/// How many samples become one: hi-res goes to 44.1 or 48 kHz and the rest stays as it is.
fn step_of(rate: u32) -> Outcome<usize> {
    match rate {
        0..=48000 => Ok(1),
        _ if rate % 44100 == 0 => Ok((rate / 44100) as usize),
        _ if rate % 48000 == 0 => Ok((rate / 48000) as usize),
        _ => Err(format!("unexpected rate: {rate} Hz")),
    }
}

trait Writer {
    /// Samples from -1 to 1, one list per channel.
    fn write(&mut self, music: &[Vec<f64>]) -> Outcome<()>;
    fn finish(&mut self) -> Outcome<()>;
}

struct Mp3 {
    lame: lame::lame_t,
    file: File,
    buffer: Vec<u8>,
}

impl Mp3 {
    fn new(target: &str, channels: usize, rate: u32) -> Outcome<Self> {
        let encoder = unsafe { lame::lame_init() };
        if encoder.is_null() {
            return Err("no memory".into());
        }
        let file = File::options().read(true).write(true).create(true).truncate(true).open(target);
        let mp3 = Self { lame: encoder, file: match file {
            Ok(file) => file,
            Err(e) => { unsafe { lame::lame_close(encoder) }; return Err(text(e)); }
        }, buffer: Vec::new() };
        let ready = unsafe {
            lame::lame_set_num_channels(encoder, channels as c_int) == 0
                && lame::lame_set_in_samplerate(encoder, rate as c_int) == 0
                && lame::lame_set_out_samplerate(encoder, rate as c_int) == 0
                && lame::lame_set_brate(encoder, 320) == 0
                && lame::lame_set_quality(encoder, 2) == 0
                && lame::lame_set_bWriteVbrTag(encoder, 1) == 0  // the exact length, for players without gaps
                && lame::lame_init_params(encoder) == 0
        };
        if ready { Ok(mp3) } else { Err(format!("LAME does not take {channels} channels at {rate} Hz")) }
    }

    fn keep(&mut self, size: c_int) -> Outcome<()> {
        if size < 0 {
            return Err(format!("LAME failed ({size})"));
        }
        self.file.write_all(&self.buffer[..size as usize]).map_err(text)
    }
}

impl Writer for Mp3 {
    fn write(&mut self, music: &[Vec<f64>]) -> Outcome<()> {
        let frames = music[0].len();
        self.buffer.resize(frames * 5 / 4 + 7200, 0);
        let right = music.get(1).unwrap_or(&music[0]);
        let size = unsafe {
            lame::lame_encode_buffer_ieee_double(self.lame, music[0].as_ptr(), right.as_ptr(), frames as c_int,
                                                 self.buffer.as_mut_ptr() as _, self.buffer.len() as c_int)
        };
        self.keep(size)
    }

    fn finish(&mut self) -> Outcome<()> {
        self.buffer.resize(7200, 0);
        let size = unsafe { lame::lame_encode_flush(self.lame, self.buffer.as_mut_ptr() as _, 7200) };
        self.keep(size)?;
        // LAME left the first frame empty for this.
        let size = unsafe { lame::lame_get_lametag_frame(self.lame, self.buffer.as_mut_ptr() as _, self.buffer.len() as _) } as usize;
        if size == 0 || size > self.buffer.len() {
            return Err("LAME gave no description".into());
        }
        self.file.seek(SeekFrom::Start(0)).map_err(text)?;
        self.file.write_all(&self.buffer[..size]).map_err(text)?;
        self.file.sync_all().map_err(text)
    }
}

impl Drop for Mp3 {
    fn drop(&mut self) {
        unsafe { lame::lame_close(self.lame) };
    }
}

struct Wav {
    file: BufWriter<File>,
    channels: usize,
    rate: u32,
    size: u64,
    random: Option<u64>,  // what is not already in 16 bits is dithered
}

impl Wav {
    fn new(target: &str, channels: usize, rate: u32, dither: bool) -> Outcome<Self> {
        let mut file = BufWriter::new(File::create(target).map_err(text)?);
        file.write_all(&[0; 44]).map_err(text)?;
        Ok(Self { file, channels, rate, size: 0, random: dither.then_some(0x9E37_79B9_7F4A_7C15) })
    }

    fn noise(&mut self) -> f64 {
        let Some(state) = self.random.as_mut() else { return 0.0 };
        let mut next = || {
            *state ^= *state << 13;
            *state ^= *state >> 7;
            *state ^= *state << 17;
            (*state >> 11) as f64 / (1u64 << 53) as f64
        };
        next() - next()
    }
}

impl Writer for Wav {
    fn write(&mut self, music: &[Vec<f64>]) -> Outcome<()> {
        for frame in 0..music[0].len() {
            for channel in music {
                let sample = (channel[frame] * 32768.0 + self.noise()).round().clamp(-32768.0, 32767.0) as i16;
                self.file.write_all(&sample.to_le_bytes()).map_err(text)?;
            }
        }
        self.size += (music[0].len() * music.len() * 2) as u64;
        Ok(())
    }

    fn finish(&mut self) -> Outcome<()> {
        let size = u32::try_from(self.size).ok().filter(|s| *s < u32::MAX - 36).ok_or("too long for a WAV")?;
        let frame = self.channels as u32 * 2;
        let mut head = Vec::from(*b"RIFF");
        head.extend((size + 36).to_le_bytes());
        head.extend(b"WAVEfmt \x10\0\0\0\x01\0");
        head.extend((self.channels as u16).to_le_bytes());
        head.extend(self.rate.to_le_bytes());
        head.extend((self.rate * frame).to_le_bytes());
        head.extend((frame as u16).to_le_bytes());
        head.extend(b"\x10\0data");
        head.extend(size.to_le_bytes());
        self.file.seek(SeekFrom::Start(0)).map_err(text)?;
        self.file.write_all(&head).map_err(text)?;
        self.file.flush().map_err(text)
    }
}

fn convert(source: &str, target: &str) -> Outcome<()> {
    let say = |what: &str, e: Error| format!("{what}: {e}");
    let file = File::open(source).map_err(text)?;
    let mut format = symphonia::default::get_probe()
        .format(&Hint::new(), MediaSourceStream::new(Box::new(file), Default::default()),
                &FormatOptions { enable_gapless: true, ..Default::default() }, &MetadataOptions::default())
        .map_err(|e| say("unknown music", e))?
        .format;
    let track = format.tracks().iter().find(|t| t.codec_params.codec != CODEC_TYPE_NULL).ok_or("no music inside")?;
    let (id, params) = (track.id, track.codec_params.clone());
    let exact = params.codec == symphonia::core::codecs::CODEC_TYPE_FLAC;
    let mut decoder = symphonia::default::get_codecs()
        .make(&params, &DecoderOptions { verify: exact })
        .map_err(|e| say("no decoder", e))?;

    let mut out: Option<(usize, u32, Option<Decimator>, Box<dyn Writer>)> = None;
    let mut frames = 0u64;
    loop {
        let packet = match format.next_packet() {
            Ok(packet) => packet,
            // Also how a cut file ends: the count below tells one from the other.
            Err(Error::IoError(e)) if e.kind() == std::io::ErrorKind::UnexpectedEof => break,
            Err(e) => return Err(say("the music cannot be read", e)),
        };
        if packet.track_id() != id {
            continue;
        }
        let music = decoder.decode(&packet).map_err(|e| say("damaged music", e))?;
        let spec = *music.spec();
        let channels = spec.channels.count();
        if out.is_none() {
            if channels > 2 {
                return Err(format!("{channels} channels"));
            }
            let step = step_of(spec.rate)?;
            let rate = spec.rate / step as u32;
            let writer: Box<dyn Writer> = if target.ends_with(".mp3") { Box::new(Mp3::new(target, channels, rate)?) }
                else { Box::new(Wav::new(target, channels, rate, step > 1 || !exact || params.bits_per_sample != Some(16))?) };
            out = Some((channels, spec.rate, (step > 1).then(|| Decimator::new(step, channels)), writer));
        }
        let (planes, rate, decimator, writer) = out.as_mut().unwrap();
        if (*planes, *rate) != (channels, spec.rate) {
            return Err("the music changed halfway".into());
        }
        if music.frames() == 0 {
            continue;
        }
        let mut samples = SampleBuffer::<f64>::new(music.capacity() as u64, spec);
        samples.copy_planar_ref(music);
        let samples = samples.samples();
        let count = samples.len() / channels;
        frames += count as u64;
        let mut music: Vec<Vec<f64>> = samples.chunks(count).map(<[f64]>::to_vec).collect();
        if let Some(d) = decimator {
            music = d.take(&music);
        }
        if !music[0].is_empty() {
            writer.write(&music)?;
        }
    }
    let (_, _, decimator, mut writer) = out.ok_or("no music inside")?;
    if exact {
        if params.n_frames.is_some_and(|promised| promised > 0 && promised != frames) {
            return Err(format!("{frames} samples instead of {}", params.n_frames.unwrap_or(0)));
        }
        if decoder.finalize().verify_ok == Some(false) {
            return Err("the music is not what its FLAC says".into());
        }
    }
    if let Some(mut d) = decimator {
        writer.write(&d.rest())?;
    }
    writer.finish()
}

/// 0 when `target`, an .mp3 or a .wav by its name, is complete. Otherwise `why` says what happened.
/// # Safety
/// `source` and `target` are C strings, and `why` has room for `size` bytes.
#[no_mangle]
pub unsafe extern "C" fn lossy(source: *const c_char, target: *const c_char, why: *mut c_char, size: usize) -> c_int {
    let (source, target) = (CStr::from_ptr(source).to_str(), CStr::from_ptr(target).to_str());
    let problem = match (source, target) {
        (Ok(source), Ok(target)) => match catch_unwind(AssertUnwindSafe(|| convert(source, target))) {
            Ok(Ok(())) => return 0,
            Ok(Err(problem)) => problem,
            Err(_) => "the converter failed".into(),
        },
        _ => "the name is not UTF-8".into(),
    };
    if size > 0 {
        let text = &problem.as_bytes()[..problem.len().min(size - 1)];
        std::ptr::copy_nonoverlapping(text.as_ptr(), why as *mut u8, text.len());
        *why.add(text.len()) = 0;
    }
    1
}
