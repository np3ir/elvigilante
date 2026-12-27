import os
import subprocess

from utils import other_formats as of


def put(root, rel, data=b'x'):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def files(root):
    return sorted(os.path.relpath(os.path.join(d, n), root).replace(os.sep, '/')
                  for d, _s, names in os.walk(root) for n in names)


def fake_ffmpeg(cmd, check):
    with open(cmd[-1], 'wb') as f:
        f.write(b'converted')


def test_mp3_leaves_no_flac_and_keeps_the_folders(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'A/Artist/Album/01. Song.flac')
    put(work, 'A/Artist/Album/cover.jpg')
    assert of.deliver(work, out, 'mp3', print, run=fake_ffmpeg) == 1
    assert files(out) == ['_Otros formatos/MP3/A/Artist/Album/01. Song.mp3',
                          '_Otros formatos/MP3/A/Artist/Album/cover.jpg']


def test_what_is_already_there_is_not_overwritten(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Song.flac')
    old = put(out, '_Otros formatos/AAC/Album/Song.m4a', b'old')
    assert of.deliver(work, out, 'aac', print, run=fake_ffmpeg) == 0
    with open(old, 'rb') as f:
        assert f.read() == b'old'


def test_atmos_keeps_only_songs_with_an_atmos_mix(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Surround.m4a')
    put(work, 'Album/Stereo.flac')
    codec = lambda p: 'eac3' if p.endswith('.m4a') else 'flac'
    assert of.deliver(work, out, 'atmos', print, codec=codec) == 1
    assert files(out) == ['_Otros formatos/Atmos/Album/Surround.m4a']


def test_any_sends_a_flac_to_the_library_and_the_rest_apart(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/One.flac')
    put(work, 'Album/Two.m4a')
    assert of.deliver(work, out, 'any', print) == 2
    assert files(out) == ['Album/One.flac', '_Otros formatos/Sin FLAC/Album/Two.m4a']


def test_a_failed_conversion_is_said_and_nothing_half_done_stays(tmp_path):
    work, out = str(tmp_path / 'w'), str(tmp_path / 'music')
    put(work, 'Album/Song.flac')

    def broken(cmd, check):
        raise subprocess.CalledProcessError(1, cmd)

    said = []
    assert of.deliver(work, out, 'mp3', said.append, run=broken) == 0
    assert 'not delivered' in said[0] and files(out) == []
