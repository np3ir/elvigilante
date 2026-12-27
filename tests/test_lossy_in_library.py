"""MP3, AAC and Atmos live in the library beside the FLAC: neither stops nor removes the other."""
import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

import isrc_dedupe
from orpheus.isrc_library_index import IsrcLibraryIndex
from orpheus.library_dedup import decision, replace_worse
from tests.test_library_nightly_zeros import load
from utils import other_formats as of
from utils import stage_publish as sp
from utils.models import CodecEnum

pytestmark = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')), reason='needs ffmpeg')
ISRC = 'TEST00000001'
quiet = lambda *a, **k: None   # noqa: E731


def song(path, isrc=ISRC, title='Song'):
    """A real tagged file; the extension says which kind."""
    path = str(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    codec = {'.flac': ['-c:a', 'flac'], '.mp3': ['-c:a', 'libmp3lame', '-b:a', '320k'],
             '.m4a': ['-c:a', 'aac', '-b:a', '256k']}[os.path.splitext(path)[1]]
    flac = path if path.endswith('.flac') else path + '.flac'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=1000:r=44100:d=3', '-ac', '2', flac], check=True)
    from mutagen.flac import FLAC
    audio = FLAC(flac)
    audio.update({'isrc': isrc, 'title': title, 'artist': 'Art'})
    audio.save()
    if flac != path:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', flac, *codec, path], check=True)
        (of._tag_mp3 if path.endswith('.mp3') else of._tag_m4a)(path, audio)
        os.remove(flac)
    return path


@pytest.fixture
def lib(tmp_path):
    root = tmp_path / 'music'
    root.mkdir()
    index = IsrcLibraryIndex(str(root), str(tmp_path / 'index'))
    yield root, index
    index.close()


def names(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())


def wanted(codec):
    return SimpleNamespace(tags=SimpleNamespace(isrc=ISRC), codec=codec, bit_depth=16, sample_rate=44.1, bitrate=320,
                           duration=3, artists=['Art'], name='Song', id='1')


@pytest.mark.parametrize('ext', ['.mp3', '.m4a'])
@pytest.mark.parametrize('upgrade', [True, False])
def test_the_flac_comes_down_beside_an_mp3_or_aac(lib, tmp_path, ext, upgrade):
    root, index = lib
    song(root / 'A' / 'Art' / '(2020) Alb' / ('01. Song' + ext))
    index.build()
    where = str(root / 'A' / 'Art' / '(2020) Alb' / '01. Song.flac')
    assert index.find(ISRC) is None and decision(index, wanted(CodecEnum.FLAC), where, upgrade) == (None, where)
    song(tmp_path / 'stage' / 'A' / 'Art' / '(2020) Alb' / '01. Song.flac')
    stats = sp.publish_dir(str(tmp_path / 'stage'), str(root), index, log=quiet, upgrade=upgrade)
    assert (stats['moved'], stats['skipped'], stats['upgraded']) == (1, 0, 0)
    assert names(root) == sorted(['A/Art/(2020) Alb/01. Song' + ext, 'A/Art/(2020) Alb/01. Song.flac'])
    assert replace_worse(index, where, log=quiet) == []


def test_a_lossy_download_still_sees_every_copy(lib):
    root, index = lib
    old = song(root / 'A' / 'Song.mp3')
    index.build()
    assert decision(index, wanted(CodecEnum.MP3), str(root / 'B' / 'Song.mp3'))[0] == old
    assert [c.path for c in index.candidates(ISRC, lossy=True)] == [old]


def test_the_cleanup_plan_leaves_lossy_copies_alone(lib):
    root, index = lib
    song(root / 'A' / 'Song.flac')
    song(root / 'A' / 'Song.mp3')
    song(root / 'B' / 'Song.m4a')
    index.build()
    assert isrc_dedupe.make_plan(index, progress=quiet)['groups'] == []
    song(root / 'B' / 'Song.flac')
    index.build()
    plan = isrc_dedupe.make_plan(index, progress=quiet)
    assert [os.path.splitext(m['path'])[1] for g in plan['groups'] for m in g['move']] == ['.flac'] and not plan['review']


def test_failed_conversions_are_not_library_copies(lib):
    root, index = lib
    song(root / of.FAILED / 'MP3' / 'A' / 'Song.flac')
    index.build()
    assert index.row_count() == 0


def test_the_nightly_job_leaves_lossy_copies_alone(monkeypatch, tmp_path):
    mod, root = load(monkeypatch, tmp_path)
    album = root + 'A/Art/(2020) Alb/'
    rows = {}
    for name, isrc, bits in (('01. Song.flac', 'ONE', 16), ('01. Song.mp3', 'TWO', 0), ('02. Song.flac', 'THREE', 16)):
        os.makedirs(album, exist_ok=True)
        with open(album + name, 'wb') as f:
            f.write(b'x')
        rows[album + name] = [album + name, '1', '1', 'art|song', isrc, '3.00', '2', str(bits), '44100']
    mod.dedup_other_isrc(rows, mod.Changes(), quiet)
    assert os.path.exists(album + '01. Song.mp3')
    assert sum(os.path.exists(album + n) for n in ('01. Song.flac', '02. Song.flac')) == 1      # as before


# ---- where it is delivered ----

def test_the_mp3_lands_in_the_album_folder_the_flac_already_has(lib, tmp_path):
    root, index = lib
    song(root / 'A' / 'Art' / '(2020) Alb' / '01. Song.flac')
    index.build()
    work = tmp_path / 'work'
    song(work / 'A' / 'Art' / '(2021) Alb (Deluxe Edition)' / '01. Song.flac')
    resolver = sp._resolver(index, str(root), str(tmp_path), quiet)
    assert of.deliver(str(work), str(root), 'mp3', quiet, resolver=resolver) == 1
    assert names(root) == ['A/Art/(2020) Alb/01. Song.flac', 'A/Art/(2020) Alb/01. Song.mp3']


# ---- not downloading again in MP3/AAC what is already there (setting other_formats_skip_owned) ----

@pytest.mark.parametrize('ext', ['.flac', '.mp3', '.m4a'])
def test_any_copy_counts_for_an_mp3_or_aac(lib, ext):
    import artist_best_quality as abq
    root, index = lib
    old = song(root / 'A' / ('Song' + ext))
    index.build()
    assert [c.path for c in abq.owned_copies(index, ISRC, {'deezer': [1]}, ['deezer'], lossy=True)] == [old]
    assert bool(abq.owned_copies(index, ISRC, {'deezer': [1]}, ['deezer'], lossy=False)) == (ext == '.flac')


def test_a_song_converted_outside_is_recognised_without_a_new_scan(lib):
    root, index = lib
    flac = song(root / 'A' / 'Song.flac')
    index.build()
    os.remove(flac)
    aac = song(root / 'A' / 'Song.m4a')
    assert [c.path for c in index.candidates(ISRC, lossy=True)] == [aac]
    assert index.candidates(ISRC) == []                                  # the FLAC is gone: it can be asked for again
    os.remove(aac)
    assert index.candidates(ISRC, lossy=True) == []


def test_another_song_under_the_same_name_is_not_taken_for_it(lib):
    root, index = lib
    flac = song(root / 'A' / 'Song.flac')
    index.build()
    os.remove(flac)
    song(root / 'A' / 'Song.m4a', isrc='OTHER0000001')
    assert index.candidates(ISRC, lossy=True) == []


def test_what_is_delivered_counts_at_once_and_a_repeat_is_left_out(lib, tmp_path):
    root, index = lib
    index.build()
    said = []
    for album in ('One', 'Two'):                    # two links at the same time can bring the same song
        song(tmp_path / album / 'A' / 'Art' / album / 'Song.flac')
    assert of.deliver(str(tmp_path / 'One'), str(root), 'aac', said.append, index=index, skip_owned=True) == 1
    assert of.deliver(str(tmp_path / 'Two'), str(root), 'aac', said.append, index=index, skip_owned=True) == 0
    assert names(root) == ['A/Art/One/Song.m4a'] and 'already there' in said[-1]
    assert not list((tmp_path / 'Two').rglob('*.flac'))
    song(tmp_path / 'Three' / 'A' / 'Art' / 'Two' / 'Song.flac')
    assert of.deliver(str(tmp_path / 'Three'), str(root), 'aac', said.append, index=index) == 1      # both copies wanted


def test_an_index_that_fails_does_not_stop_the_delivery(lib, tmp_path):
    import sqlite3

    class Broken:
        def candidates(self, *a, **k):
            raise sqlite3.OperationalError('database is locked')

        def add(self, *a, **k):
            raise sqlite3.OperationalError('database is locked')
    root, _ = lib
    song(tmp_path / 'One' / 'A' / 'Art' / 'One' / 'Song.flac')
    assert of.deliver(str(tmp_path / 'One'), str(root), 'aac', print, index=Broken(), skip_owned=True) == 1
