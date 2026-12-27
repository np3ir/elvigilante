import os
import shutil
import subprocess

import pytest

from utils import other_formats as of

needs_ffmpeg = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')), reason='needs ffmpeg')


def put(root, rel, data=b'x'):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def files(root):
    return sorted(os.path.relpath(os.path.join(d, n), root).replace(os.sep, '/')
                  for d, _s, names in os.walk(root) for n in names)


def fake_convert(source, target, fmt):
    with open(target, 'wb') as f:
        f.write(b'converted')


def test_mp3_leaves_no_flac_and_keeps_the_folders(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'A/Artist/Album/01. Song.flac')
    put(work, 'A/Artist/Album/cover.jpg')
    assert of.deliver(work, out, 'mp3', print, convert=fake_convert) == 1
    assert files(out) == ['A/Artist/Album/01. Song.mp3', 'A/Artist/Album/cover.jpg']


def test_another_folder_when_the_owner_wants_one(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'A/Artist/Album/01. Song.flac')
    assert of.deliver(work, out, 'mp3', print, convert=fake_convert, folder='Para el carro') == 1
    assert files(out) == ['Para el carro/A/Artist/Album/01. Song.mp3']


def test_the_flac_and_the_lyrics_of_the_library_are_left_alone(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    flac, lyrics = put(out, 'Album/Song.flac', b'mine'), put(out, 'Album/Song.lrc', b'mine')
    put(work, 'Album/Song.flac')
    put(work, 'Album/Song.lrc')
    put(work, 'Album/.orpheus-lyrics-Song.lrc')         # waits for a FLAC delivery: not a file to hand over
    assert of.deliver(work, out, 'mp3', print, convert=fake_convert) == 1
    assert files(out) == ['Album/Song.flac', 'Album/Song.lrc', 'Album/Song.mp3']
    for path in (flac, lyrics):
        with open(path, 'rb') as f:
            assert f.read() == b'mine'


def test_what_is_already_there_is_not_overwritten(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Song.flac')
    old = put(out, 'Album/Song.m4a', b'old')
    assert of.deliver(work, out, 'aac', print, convert=fake_convert) == 0
    with open(old, 'rb') as f:
        assert f.read() == b'old'


def test_atmos_keeps_only_songs_with_an_atmos_mix(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Surround.m4a')
    put(work, 'Album/Stereo.flac')
    codec = lambda p: 'eac3' if p.endswith('.m4a') else 'flac'
    assert of.deliver(work, out, 'atmos', print, codec=codec) == 1
    assert files(out) == ['Album/Surround (Atmos).m4a']     # an AAC of the same song is .m4a too


def test_any_sends_a_flac_to_the_library_wherever_the_rest_goes(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/One.flac')
    put(work, 'Album/Two.m4a')
    assert of.deliver(work, out, 'any', print, folder='Aparte') == 2
    assert files(out) == ['Album/One.flac', 'Aparte/Album/Two.m4a']


def test_a_failed_conversion_is_said_and_nothing_half_done_stays(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Song.flac')

    def broken(source, target, fmt):
        raise subprocess.CalledProcessError(1, 'ffmpeg')

    said = []
    assert of.deliver(work, out, 'mp3', said.append, convert=broken) == 0
    assert 'not delivered' in said[0]
    kept = '_Errores de conversion/MP3/Album/Song.flac'
    assert files(out) == [kept, '_Errores de conversion/conversion_errors.log'] and files(work) == []
    with open(os.path.join(out, of.FAILED, 'conversion_errors.log'), encoding='utf-8') as f:
        line = f.read()
    assert line.count('\n') == 1 and 'MP3' in line and 'Song.flac' in line and 'exit status 1' in line


def test_a_flac_that_cannot_be_kept_apart_stays_where_it_is(tmp_path):
    work = str(tmp_path / 'w')
    put(work, 'Album/Song.flac')
    out = put(str(tmp_path), 'music', b'a file, not a folder: nothing can be written in it')
    said = []
    assert of.deliver(work, out, 'mp3', said.append, convert=fake_convert) == 0
    assert files(work) == ['Album/Song.flac'] and work in said[-1]
    assert of.clean(work) is False and files(work) == ['Album/Song.flac']
    os.remove(os.path.join(work, 'Album', 'Song.flac'))
    assert of.clean(work) is True and not os.path.exists(work)


def test_delivering_again_after_each_batch_only_handles_what_is_new(tmp_path):
    work, out, said = str(tmp_path / 'w'), str(tmp_path / 'music'), []
    put(work, 'Album/One.flac')
    assert of.deliver(work, out, 'mp3', said.append, convert=fake_convert) == 1
    put(work, 'Album/Two.flac')
    assert of.deliver(work, out, 'mp3', said.append, convert=fake_convert) == 1
    assert said == []
    assert files(out) == ['Album/One.mp3', 'Album/Two.mp3']


# ---- the real conversion ----

COVER = (b'\x89PNG\r\n\x1a\n' + bytes.fromhex(
    '0000000d4948445200000001000000010802000000907753de'
    '0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082'))
TAGS = {'TITLE': 'Canción', 'ARTIST': ['Uno', 'AC/DC'], 'ALBUMARTIST': 'Uno', 'ALBUM': 'Álbum', 'DATE': '2021-03-04',
        'TRACKNUMBER': '03', 'TOTALTRACKS': '12', 'DISCNUMBER': '01', 'TOTALDISCS': '02', 'ISRC': 'ESA012239568',
        'BPM': '127.5', 'KEY': 'Am', 'COMMENT': 'TIDAL 12/27/26', 'BARCODE': '8445490565806', 'LABEL': 'Sello',
        'ITUNESADVISORY': '1', 'PRODUCER': 'Ana', 'LYRICS': 'la la'}


def make_flac(path, rate=44100, bits=16, seconds=1, **more):
    from mutagen.flac import FLAC, Picture
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'sine=1000:r={rate}:d={seconds}', '-ac', '2',
                    '-sample_fmt', 's16' if bits == 16 else 's32', path], check=True)
    audio = FLAC(path)
    audio.delete()
    for key, value in dict(TAGS, **more).items():
        audio[key] = value
    picture = Picture()
    picture.type, picture.mime, picture.data = 3, 'image/png', COVER
    audio.add_picture(picture)
    audio.save()
    return path


def converted(tmp_path, fmt, **flac):
    source = make_flac(str(tmp_path / 'w' / 'Song.flac'), **flac)
    target = str(tmp_path / ('Song' + of.LOSSY[fmt][0]))
    of.convert(source, target, fmt)
    return target


@pytest.fixture(params=['house', 'no fdkaac'])
def encoder(request, monkeypatch):
    """Without fdkaac (Windows without Docker) FFmpeg's own AAC takes its place."""
    if request.param == 'no fdkaac':
        which = shutil.which
        monkeypatch.setattr(of.shutil, 'which', lambda name: None if name == 'fdkaac' else which(name))


@needs_ffmpeg
@pytest.mark.parametrize('fmt', ['mp3', 'aac'])
@pytest.mark.parametrize('rate, expected', [(44100, 44100), (48000, 48000), (88200, 44100), (96000, 48000),
                                            (176400, 44100), (192000, 48000)])
def test_hi_res_comes_down_to_its_own_family(tmp_path, encoder, fmt, rate, expected):
    import mutagen
    info = mutagen.File(converted(tmp_path, fmt, rate=rate, bits=16 if rate <= 48000 else 24)).info
    assert info.sample_rate == expected
    assert abs(info.length - 1) < 0.1


@needs_ffmpeg
def test_mp3_is_320_and_carries_every_tag_where_players_look(tmp_path):
    from mutagen.id3 import ID3
    from mutagen.mp3 import MP3
    path = converted(tmp_path, 'mp3')
    assert round(MP3(path).info.bitrate, -3) == 320000
    tags = ID3(path, translate=False)
    assert tags.version == (2, 3, 0)
    assert tags['TPE1'].text == ['Uno; AC/DC']
    assert (tags['TSRC'].text, tags['TBPM'].text, tags['TKEY'].text) == (['ESA012239568'], ['127.5'], ['Am'])
    assert tags['TIT2'].text == ['Canción'] and tags['TPE2'].text == ['Uno']
    assert tags.getall('COMM')[0].text == ['TIDAL 12/27/26']
    assert tags.getall('USLT')[0].text == 'la la'
    extra = {f.desc.upper(): f.text[0] for f in tags.getall('TXXX')}
    assert extra['BARCODE'] == '8445490565806' and extra['PRODUCER'] == 'Ana'
    assert tags.getall('APIC')[0].data == COVER


@needs_ffmpeg
def test_m4a_carries_every_tag_where_players_look(tmp_path, encoder):
    from mutagen.mp4 import MP4
    tags = MP4(converted(tmp_path, 'aac')).tags
    own = lambda name: [bytes(v).decode() for v in tags['----:com.apple.iTunes:' + name]]
    assert tags['\xa9ART'] == ['Uno', 'AC/DC'] and tags['aART'] == ['Uno']
    assert tags['\xa9nam'] == ['Canción'] and tags['\xa9day'] == ['2021-03-04']
    assert tags['trkn'] == [(3, 12)] and tags['disk'] == [(1, 2)]
    assert tags['tmpo'] == [128] and own('BPM') == ['127.5']
    assert own('ISRC') == ['ESA012239568']
    assert own('KEY') == ['Am'] and own('initialkey') == ['Am']
    assert own('BARCODE') == ['8445490565806'] and own('PRODUCER') == ['Ana'] and own('LABEL') == ['Sello']
    assert tags['\xa9lyr'] == ['la la'] and tags['rtng'] == [1]
    assert bytes(tags['covr'][0]) == COVER


@needs_ffmpeg
def test_mixed_in_key_data_is_not_taken_for_the_key(tmp_path):
    from mutagen.id3 import ID3
    path = converted(tmp_path, 'mp3', INITIALKEY='3A', KEY='eyJrZXkiOiIzQSJ9')
    tags = ID3(path)
    assert tags['TKEY'].text == ['3A']
    assert {f.desc: f.text for f in tags.getall('TXXX')}['KEY'] == ['eyJrZXkiOiIzQSJ9']


@needs_ffmpeg
def test_aac_uses_fdkaac_at_256_where_it_is_installed(tmp_path):
    if not shutil.which('fdkaac'):
        pytest.skip('fdkaac is in the Docker image')
    from mutagen.mp4 import MP4
    source = str(tmp_path / 'w' / 'Noise.flac')
    make_flac(source)
    noise = source + '.flac'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'anoisesrc=d=5:r=44100:a=0.3', '-ac', '2', noise],
                   check=True)
    of.convert(noise, str(tmp_path / 'n.m4a'), 'aac')
    audio = MP4(str(tmp_path / 'n.m4a'))
    assert 'fdkaac' in audio.tags['\xa9too'][0]
    assert abs(audio.info.bitrate - 256000) < 15000


@needs_ffmpeg
def test_the_original_is_untouched_and_a_broken_one_leaves_nothing(tmp_path):
    source = make_flac(str(tmp_path / 'w' / 'Song.flac'), rate=96000, bits=24)
    with open(source, 'rb') as f:
        before = f.read()
    for fmt in of.LOSSY:
        of.convert(source, str(tmp_path / ('Song' + of.LOSSY[fmt][0])), fmt)
    with open(source, 'rb') as f:
        assert f.read() == before
    broken = put(str(tmp_path), 'bad/Song.flac', b'not a flac')
    said = []
    assert of.deliver(str(tmp_path / 'bad'), str(tmp_path / 'music'), 'aac', said.append) == 0
    assert 'not delivered' in said[0]
    assert files(str(tmp_path / 'music')) == ['_Errores de conversion/AAC/Song.flac',
                                              '_Errores de conversion/conversion_errors.log']
    assert os.listdir(os.path.dirname(broken)) == []


@needs_ffmpeg
@pytest.mark.parametrize('fmt', ['mp3', 'aac'])
def test_a_song_that_comes_out_short_is_not_delivered(tmp_path, encoder, fmt):
    whole = make_flac(str(tmp_path / 'a' / 'Song.flac'), seconds=8)
    with open(whole, 'rb') as f:
        data = f.read()
    cut = put(str(tmp_path), 'w/Song.flac', data[:len(data) // 2])      # a download cut in half
    with pytest.raises(of.ConversionError):
        of.convert(cut, str(tmp_path / ('Song' + of.LOSSY[fmt][0])), fmt)
    assert files(str(tmp_path / 'w')) == ['Song.flac'] and not list(tmp_path.glob('Song*'))


@needs_ffmpeg
@pytest.mark.parametrize('fmt, field', [('mp3', 'TPE1'), ('aac', '\xa9ART')])
def test_artists_with_commas_stay_as_they_are(tmp_path, fmt, field):
    import mutagen
    tags = mutagen.File(converted(tmp_path, fmt, ARTIST='Uno, Dos, Tyler, The Creator')).tags
    assert list(tags[field]) == ['Uno, Dos, Tyler, The Creator']


# ---- going on after a stop ----

@needs_ffmpeg
def test_a_stopped_link_goes_on_where_it_was(tmp_path):
    work, out, config = str(tmp_path / 'w'), str(tmp_path / 'music'), str(tmp_path / 'config')
    os.makedirs(config)
    record = of.Record(config, 'tidal:album:1', 'mp3')
    make_flac(os.path.join(work, 'Album', 'Song.flac'))
    of.deliver(work, out, 'mp3', print, record=record)
    assert of.Record(config, 'tidal:album:1', 'mp3').present() == {'ESA012239568'}
    assert of.Record(config, 'tidal:album:1', 'aac').present() == set()       # another format
    assert of.Record(config, 'tidal:album:2', 'mp3').present() == set()       # another album has it too
    os.remove(os.path.join(out, 'Album', 'Song.mp3'))
    assert record.present() == set()                                          # deleted: comes down again
