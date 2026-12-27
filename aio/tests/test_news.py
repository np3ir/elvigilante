"""2.6.0: videos of playlists, a visible update notice and a useful progress line."""
import json
import re
import sys
import time
from pathlib import Path

import pytest

from aio import messages, update
from aio.jobs import JobQueue
from utils import tidal_videos

LIST = '11111111-2222-3333-4444-555555555555'


class Core:
    def __init__(self, on):
        self.settings = {'global': {'artist_downloading': {'download_videos': on}}}


@pytest.fixture
def ran(monkeypatch):
    calls = []
    monkeypatch.setattr(tidal_videos, 'run', lambda orpheus, links, out=None: calls.extend(links) or 0)
    return calls


def test_the_videos_of_a_tidal_playlist(ran):
    tidal_videos.of_playlist(Core(True), 'tidal', LIST)
    tidal_videos.of_playlist(Core(False), 'tidal', LIST)
    assert ran == [f'https://tidal.com/playlist/{LIST}']


def test_other_playlists_say_why_there_are_no_videos(ran, capsys):
    tidal_videos.of_playlist(Core(True), 'deezer', '1')
    said = capsys.readouterr().out.strip()
    assert not ran and messages.summary(said, 'es') == 'Videos: solo las playlists de TIDAL los traen'
    assert messages.summary(said, 'en') == 'Videos: only TIDAL playlists have them'


def test_no_videos_is_said():
    assert messages.summary('• videos: none in this link', 'es') == 'Videos: este enlace no tiene'
    assert messages.summary('• videos: none in this link', 'en') == 'Videos: none in this link'


def test_progress_says_the_song():
    assert messages.progress('Track 5/48', 'es') == 'Canción 5 de 48'
    assert messages.progress('Track 5/48', 'en') == 'Song 5 of 48'
    assert messages.progress('probed 25/50 ISRCs across services...', 'es') == 'Buscando: 25/50'


def test_the_song_number_stays_while_it_downloads(tmp_path):
    cmd = [sys.executable, '-c', 'import time; print("    Track 2/6"); print("Downloading audio...", flush=True); time.sleep(20)']
    queue = JobQueue(cmd, tmp_path, tmp_path / 'logs', tmp_path / 's', tmp_path, recover=lambda *a, **k: None)
    try:
        job = queue.get(queue.submit('https://tidal.com/album/1', 'best'))
        for _ in range(100):
            if job.progress:
                break
            time.sleep(0.05)
        time.sleep(0.3)
        assert job.progress == 'Track 2/6'
    finally:
        queue.cancel_all()
        queue.close()


@pytest.mark.parametrize('current, latest, newer', [
    ('2.5.0', 'v2.6.0', '2.6.0'), ('2.9.0', 'v2.10.0', '2.10.0'), ('2.6.0', 'v2.6.0', ''),
    ('2.6.0', 'v2.5.0', ''), ('dev', 'v2.6.0', ''), ('2.5.0', '', ''),
])
def test_only_a_newer_version_is_announced(current, latest, newer):
    assert update.Checker(current, fetch=lambda: latest).newer() == newer


def test_no_internet_is_quiet_and_the_answer_is_kept():
    calls = []

    def fetch():
        calls.append(1)
        raise OSError('offline')

    check = update.Checker('2.5.0', fetch=fetch)
    assert check.newer() == '' and check.newer() == '' and len(calls) == 1


def test_how_many_at_once_is_saved_in_settings(tmp_path):
    from fastapi.testclient import TestClient
    from aio.app import create_app
    data, music = tmp_path / 'data', tmp_path / 'music'
    (data / 'config').mkdir(parents=True)
    music.mkdir()
    path = data / 'config' / 'settings.json'
    path.write_text('{"global": {}}', encoding='utf-8')
    head = {'Host': 'localhost', 'Origin': 'http://localhost'}
    with TestClient(create_app(data_dir=data, music_dir=music, abq_cmd=['x'])) as client:
        assert client.post('/api/settings', json={'quality': 'best', 'parallel': 2}, headers=head).status_code == 200
        assert json.loads(path.read_text(encoding='utf-8'))['global']['artist_best_quality']['parallel_downloads'] == 2
        assert client.post('/api/settings', json={'quality': 'best', 'parallel': 9}, headers=head).status_code == 422
        assert '<option value="2" selected>' in client.get('/ajustes?lang=es', headers=head).text


def test_a_playlist_without_videos_says_so(monkeypatch, capsys, tmp_path):
    from types import SimpleNamespace
    orpheus = SimpleNamespace(settings={'global': {'general': {'download_path': str(tmp_path)}}},
                              load_module=lambda name: SimpleNamespace(session=SimpleNamespace(sessions={'TV': 1})))
    monkeypatch.setattr(tidal_videos, 'listed', lambda client, kind, ident: ('Mix', None, []))
    monkeypatch.setitem(sys.modules, 'utils.utils', SimpleNamespace(sanitise_name=str))
    assert tidal_videos.run(orpheus, [f'https://tidal.com/playlist/{LIST}']) == 0
    assert '• videos: none in this link' in capsys.readouterr().out


def test_after_a_failed_check_it_asks_again_soon(monkeypatch):
    now, calls = [1000.0], []
    monkeypatch.setattr(update.time, 'monotonic', lambda: now[0])

    def fetch():
        calls.append(1)
        if len(calls) == 1:
            raise OSError('offline')
        return 'v2.7.0'

    check = update.Checker('2.6.0', fetch=fetch)
    assert check.newer() == ''
    now[0] += update.RETRY + 1
    assert check.newer() == '2.7.0'


def test_the_downloader_keeps_every_choice_the_page_saves():
    # core.py rewrites settings.json on each download and drops keys it has no default for
    core = (Path(__file__).parents[2] / 'orpheus' / 'core.py').read_text(encoding='utf-8')
    for section, keys in (('artist_best_quality', ('default_quality', 'disabled_services', 'parallel_downloads', 'lyrics_folder',
                                                   'other_formats_folder', 'other_formats_skip_owned')),
                          ('artist_downloading', ('download_videos',))):
        defaults = re.split(rf'"{section}":\s*\{{', core, maxsplit=1)[1].split('}', 1)[0]
        for key in keys:
            assert f'"{key}"' in defaults, key


def test_downloads_are_dated_in_the_owner_s_time_zone(tmp_path):
    from fastapi.testclient import TestClient
    from aio.app import create_app
    head = {'Host': 'localhost', 'Origin': 'http://localhost'}
    cmd = [sys.executable, '-c', 'import os; print("• tz " + os.environ.get("TZ", "none")); print("Done.")']
    with TestClient(create_app(data_dir=tmp_path / 'data', music_dir=tmp_path, abq_cmd=cmd)) as client:
        post = lambda path, body: client.post(path, json=body, headers=head)
        assert post('/api/timezone', {'name': '../../etc'}).status_code == 400
        assert post('/api/timezone', {'name': 'America/New_York'}).status_code == 200
        job = post('/api/jobs', {'url': 'https://tidal.com/album/1'}).json()['id']
        for _ in range(200):
            out = client.get(f'/api/jobs/{job}', headers=head).json()
            if out['state'] == 'done':
                break
            time.sleep(0.05)
        assert 'America/New_York' in (tmp_path / 'data' / 'config' / 'logs' / f'{job}.log').read_text(encoding='utf-8')


def test_the_comment_names_the_service_and_date_only():
    code = (Path(__file__).parents[2] / 'orpheus' / 'tagging.py').read_text(encoding='utf-8')
    assert """provenance_comment = f'{service_name} {today.strftime("%m/%d/%y")}'""" in code
