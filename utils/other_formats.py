"""Downloads in other formats than the library's FLAC: MP3, AAC, Dolby Atmos, or the best
there is when no service has a FLAC. They are downloaded to a work folder and delivered
beside the FLAC in the library, or in the folder the owner chose (setting
artist_best_quality.other_formats_folder). The duplicate check does not count them
(IsrcLibraryIndex.candidates), so a lossy copy cannot stop the FLAC of the same song. The
other way round, other_formats_skip_owned leaves out of an MP3/AAC run what is there in any format."""
import contextlib
import os
import shutil
import sqlite3
import subprocess
import time

FOLDER = '_Otros formatos'             # the name offered when they go apart
FAILED = '_Errores de conversion'      # the FLAC of what could not be converted, away from the albums
LOSSY = {'mp3': ('.mp3', ['-c:a', 'libmp3lame', '-b:a', '320k', '-id3v2_version', '3']),
         'aac': ('.m4a', ['-c:a', 'aac', '-b:a', '256k'])}
NAMES = {'mp3': 'MP3', 'aac': 'AAC', 'atmos': 'Atmos', 'any': 'Sin FLAC'}
ATMOS_CODECS = {'eac3', 'ac4'}
AUDIO = {'.flac', '.m4a', '.mp3', '.ogg', '.opus', '.wav', '.aac', '.alac'}
ATMOS_MARK = ' (Atmos)'                # an AAC of the same song is .m4a too
SIDECARS = {'.lrc', '.jpg', '.png'}


def env_for_orpheus() -> dict:
    """What lets one orpheus.py run take something else than stereo FLAC."""
    return {'ORPHEUS_FLAC_ONLY': '0'}


class ConversionError(Exception):
    pass


def _run(*cmd) -> str:
    done = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if done.returncode:
        said = done.stderr.strip().splitlines()
        raise ConversionError(f'{os.path.basename(cmd[0])}, code {done.returncode}: {said[-1] if said else ""}')
    return done.stdout


def _seconds(path: str) -> float:
    try:
        return float(_run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path))
    except ValueError:
        return 0.0


def _verify(source: str, made: str):
    if not os.path.getsize(made):
        raise ConversionError('the result is empty')
    expected, got = _seconds(source), _seconds(made)
    if abs(expected - got) > 1:                   # the encoders add a few hundredths
        raise ConversionError(f'the result lasts {got:.1f} s and the FLAC {expected:.1f} s')


def codec_of(path: str) -> str:
    return subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                           'stream=codec_name', '-of', 'csv=p=0', path],
                          capture_output=True, text=True).stdout.strip().strip(',')


def _audio_filter(rate: int, bits: int, to_wav: bool) -> list:
    """Hi-res comes down within its own family (88.2/176.4 -> 44.1, 96/192 -> 48): players
    trip over more, and it only takes room. What is not hi-res is left as it is."""
    options = []
    if rate > 48000:
        options += [str(44100 if rate % 44100 == 0 else 48000), 'filter_size=64', 'phase_shift=10', 'cutoff=0.97']
    if to_wav and (bits > 16 or options):
        options += ['osf=s16', 'dither_method=triangular']
    return ['-af', 'aresample=' + ':'.join(options)] if options else []


def convert(source: str, target: str, fmt: str):
    """Tags and cover go along; the source is only read. Made in the work folder and then
    copied beside the target under another name: never half a file in its place. What is
    not whole (exit code, size, length) raises ConversionError and delivers nothing."""
    from mutagen.flac import FLAC
    flac = FLAC(source) if source.lower().endswith('.flac') else None
    ext = LOSSY[fmt][0]
    base = os.path.join(os.path.dirname(source), f'.{os.getpid()}')
    made, wav = base + ext, base + '.wav'
    part = f'{target}.{os.getpid()}.part{ext}'     # two downloads may share a song
    ffmpeg = ['ffmpeg', '-v', 'error', '-y', '-i', source]
    # libfdk_aac may not be shipped inside FFmpeg (GPL): its own program, fdkaac, encodes.
    fdkaac = shutil.which('fdkaac') if fmt == 'aac' and flac else None
    resample = _audio_filter(flac.info.sample_rate, flac.info.bits_per_sample, bool(fdkaac)) if flac else []
    try:
        if fdkaac:
            _run(*ffmpeg, '-map', '0:a', *resample, '-c:a', 'pcm_s16le', wav)
            _run(fdkaac, '-S', '-p', '2', '-b', '256k', '-o', made, wav)
        else:
            _run(*ffmpeg, '-map', '0:a', '-map', '0:v?', '-c:v', 'copy', '-disposition:v', 'attached_pic',
                 '-map_metadata', '0', *resample, *LOSSY[fmt][1], made)
        if flac:
            (_tag_mp3 if fmt == 'mp3' else _tag_m4a)(made, flac)
        _verify(source, made)
        shutil.copyfile(made, part)
        if os.path.getsize(part) != os.path.getsize(made):
            raise ConversionError('the copy to its folder is not whole')
        os.replace(part, target)
    finally:
        for path in (made, wav, part):
            if os.path.exists(path):
                os.remove(path)


def _tags_of(flac) -> dict:
    tags = {}
    for key, value in flac.tags or []:
        tags.setdefault(key.upper(), []).append(value)
    # KEY may hold Mixed In Key's own data: only something as short as a key is one.
    if 'INITIALKEY' not in tags and len(tags.get('KEY', ['none'])[0]) <= 3:
        tags['INITIALKEY'] = tags['KEY']
    return tags


def _tag_mp3(path: str, flac):
    """FFmpeg leaves these in TXXX frames, where players and DJ programs do not look."""
    from mutagen import id3
    tags = _tags_of(flac)
    mp3 = id3.ID3(path, translate=False)
    for key, frame in (('ARTIST', id3.TPE1), ('ISRC', id3.TSRC), ('BPM', id3.TBPM), ('INITIALKEY', id3.TKEY)):
        if key in tags:
            mp3.setall(frame.__name__, [frame(encoding=3, text=tags[key])])
    for key, frame in (('COMMENT', id3.COMM), ('LYRICS', id3.USLT)):
        if key in tags:
            for name in [n for n in mp3 if n.upper() == 'TXXX:' + key]:
                del mp3[name]
            mp3.setall(frame.__name__, [frame(encoding=3, lang='eng', desc='', text='\n'.join(tags[key]))])
    mp3.save(path, v1=0, v2_version=3, v23_sep='; ')


M4A_ATOMS = {'TITLE': '\xa9nam', 'ARTIST': '\xa9ART', 'ALBUMARTIST': 'aART', 'ALBUM': '\xa9alb', 'DATE': '\xa9day',
             'GENRE': '\xa9gen', 'COMPOSER': '\xa9wrt', 'COMMENT': '\xa9cmt', 'LYRICS': '\xa9lyr',
             'COPYRIGHT': 'cprt', 'DESCRIPTION': 'desc', 'GROUPING': '\xa9grp'}


def _tag_m4a(path: str, flac):
    """MP4 has no field for ISRC, KEY and many others, and FFmpeg drops them: they go in
    iTunes' free-form fields, where Mp3tag, Picard and DJ programs read them."""
    from mutagen.mp4 import MP4, MP4Cover
    tags = _tags_of(flac)
    audio = MP4(path)

    def number(key):
        try:
            return round(float(tags[key][0].split('/')[0]))
        except (KeyError, ValueError):
            return 0

    paired = {'TRACKNUMBER', 'TOTALTRACKS', 'DISCNUMBER', 'TOTALDISCS'}
    for key, values in tags.items():
        if key in M4A_ATOMS:
            audio[M4A_ATOMS[key]] = values
        elif key not in paired:
            name = 'initialkey' if key == 'INITIALKEY' else key
            audio['----:com.apple.iTunes:' + name] = [v.encode() for v in values]
    for atom, key, total in (('trkn', 'TRACKNUMBER', 'TOTALTRACKS'), ('disk', 'DISCNUMBER', 'TOTALDISCS')):
        if number(key):
            audio[atom] = [(number(key), number(total))]
    if 0 < number('BPM') < 65536:
        audio['tmpo'] = [number('BPM')]           # whole numbers only; the exact one is in BPM
    if 'ITUNESADVISORY' in tags:
        audio['rtng'] = [number('ITUNESADVISORY')]
    formats = {'image/jpeg': MP4Cover.FORMAT_JPEG, 'image/png': MP4Cover.FORMAT_PNG}
    covers = [MP4Cover(p.data, formats[p.mime]) for p in flac.pictures if p.mime in formats]
    if covers:
        audio['covr'] = covers
    audio.save()


class Record:
    """Which songs of a link were delivered in a format, so a link that was stopped goes on
    where it was. Per link: the same song may belong in another album or playlist too."""

    def __init__(self, config_dir: str, link: str, fmt: str):
        self.path, self.link, self.fmt = os.path.join(config_dir, 'other_formats.db'), link, fmt

    def _run(self, sql, *values):
        with contextlib.closing(sqlite3.connect(self.path, timeout=60)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS delivered '
                       '(link TEXT, fmt TEXT, isrc TEXT, path TEXT, PRIMARY KEY (link, fmt, isrc))')
            return db.execute(sql, values).fetchall()

    def add(self, source: str, target: str):
        """Only a convenience: a song without ISRC or a record that fails stops nothing."""
        from mutagen import MutagenError
        from mutagen.flac import FLAC
        try:
            for isrc in FLAC(source).get('isrc', [])[:1]:
                self._run('INSERT OR REPLACE INTO delivered VALUES (?, ?, ?, ?)', self.link, self.fmt, isrc, target)
        except (MutagenError, sqlite3.Error):
            pass

    def present(self) -> set:
        try:
            rows = self._run('SELECT isrc, path FROM delivered WHERE link = ? AND fmt = ?', self.link, self.fmt)
        except sqlite3.Error:
            return set()
        return {isrc for isrc, path in rows if os.path.exists(path)}


def _done(source: str, target: str, record):
    if record:
        record.add(source, target)
    os.remove(source)                             # the downloaded copy, never one of the library


def _keep(source: str, rel: str, out_path: str, fmt: str, error: Exception, log):
    """The FLAC of a failed conversion goes to FAILED, with a line in conversion_errors.log.
    If not even that can be written it stays in the work folder, which is then not deleted."""
    failed = os.path.join(out_path, FAILED)
    target = os.path.normpath(os.path.join(failed, NAMES[fmt], rel, os.path.basename(source)))
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(source, target)
        with open(os.path.join(failed, 'conversion_errors.log'), 'a', encoding='utf-8') as f:
            reason = ' '.join(str(error).split())
            f.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")}\t{NAMES[fmt]}\t{target}\t{reason}\n')
        log(f'   its FLAC is kept in {target}')
    except OSError as e:
        log(f'   its FLAC could not be put apart ({type(e).__name__}): look in {os.path.dirname(source)}')


def clean(work: str) -> bool:
    """Deletes the work folder, unless a FLAC that was not delivered is still in it."""
    if any(n.lower().endswith('.flac') for _d, _s, names in os.walk(work) for n in names):
        return False
    shutil.rmtree(work, ignore_errors=True)
    return True


def _library_folder(resolver, folder: str, rel: str) -> str:
    """The album folder the library already has for these songs, as for a FLAC."""
    parts = rel.split(os.sep)
    if resolver is None or len(parts) < 3:
        return rel
    from orpheus.audio_evidence import inspect_audio
    songs = (inspect_audio(os.path.join(folder, n)) for n in os.listdir(folder)
             if os.path.splitext(n)[1].lower() in AUDIO)
    return os.path.join(*resolver.resolve(tuple(parts[:3]), {s.key for s in songs if s and s.key}), *parts[3:])


def _owned(index, source: str):
    """The path of the library's copy of this song, in any format."""
    from orpheus.audio_evidence import compatible, inspect_audio
    song = inspect_audio(source) if index else None
    try:
        copies = index.candidates(song.isrc, song.key, lossy=True) if song else []
    except sqlite3.Error:                         # not known: a second copy is better than none
        copies = []
    return next((c.path for c in copies if compatible(c, song)), None)


def _tell(index, target: str):
    from orpheus.audio_evidence import inspect_audio
    try:
        song = inspect_audio(target) if index else None
        if song:
            index.add(song.isrc, target)
    except sqlite3.Error:                         # it is in its place all the same
        pass


def deliver(work: str, out_path: str, fmt: str, log, convert=convert, codec=codec_of, record=None, folder='',
            resolver=None, index=None, skip_owned=False) -> int:
    """Takes what was downloaded in `work` to its place; returns how many songs got there.
    Nothing already there is overwritten. A song that fails stays out, and is said; the
    FLAC of a failed conversion is kept (see _keep).
    `folder`: inside the music folder, '' for the library itself. `resolver`: utils.folder_match, for the ones that go to the library.
    `index`: the library's, told what arrives; with `skip_owned`, a song it has is not delivered again.
    What was converted leaves `work`, so this can be called after every batch."""
    from mutagen import MutagenError
    dest_root = os.path.join(out_path, folder)
    delivered, folders = 0, {}
    for source_dir, _dirs, names in os.walk(work):
        rel = in_library = os.path.relpath(source_dir, work)
        if any(os.path.splitext(n)[1].lower() in AUDIO for n in names):
            in_library = _library_folder(resolver, source_dir, rel)
        for name in sorted(names):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in AUDIO or name.startswith('.'):
                continue
            source = os.path.join(source_dir, name)
            try:
                root, new_ext = dest_root, ext
                if fmt == 'atmos' and codec(source) not in ATMOS_CODECS:
                    continue                      # this song has no Atmos mix
                if fmt == 'any' and ext.lower() == '.flac':
                    root = out_path               # it was a FLAC after all: to the library
                own = _owned(index, source) if skip_owned and fmt in LOSSY else None
                if own:                           # another download brought it meanwhile
                    log(f'• {name}: already there')
                    _done(source, own, record)
                    continue
                if fmt in LOSSY:
                    new_ext = LOSSY[fmt][0]
                if fmt == 'atmos':
                    stem += ATMOS_MARK
                where = in_library if root == out_path or not folder else rel
                target = os.path.normpath(os.path.join(root, where, stem + new_ext))
                if os.path.exists(target):
                    log(f'• {name}: already there')
                    if fmt in LOSSY:
                        _done(source, target, record)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if fmt in LOSSY and ext.lower() != new_ext:
                    convert(source, target, fmt)
                    _done(source, target, record)
                else:
                    shutil.move(source, target)
                delivered += 1
                _tell(index, target)
                folders[source_dir] = os.path.dirname(target)
            except (OSError, subprocess.SubprocessError, MutagenError, ConversionError) as e:
                log(f'⚠️ {name}: not delivered ({type(e).__name__})')
                if fmt in LOSSY and os.path.exists(source):
                    _keep(source, rel, out_path, fmt, e, log)
    for source_dir, target_folder in folders.items():     # lyrics and covers of what arrived
        for name in os.listdir(source_dir):
            if os.path.splitext(name)[1].lower() in SIDECARS and not name.startswith('.'):
                target = os.path.join(target_folder, name)
                if not os.path.exists(target):
                    shutil.copyfile(os.path.join(source_dir, name), target)
    return delivered
