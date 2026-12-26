import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aio import naming
from aio.app import create_app
from aio.jobs import JobQueue

O = {'Host': 'localhost:8765', 'Origin': 'http://localhost:8765'}


@pytest.fixture
def settings(dirs):
    path = dirs[0] / 'config' / 'settings.json'
    path.write_text(json.dumps({'global': {'general': {'download_path': '/music'}}}), encoding='utf-8')
    return lambda: json.loads(path.read_text(encoding='utf-8'))['global']


def save(client, folder='', folders='{artist}', names='{artist} - {title}'):
    return client.post('/api/videos', json={'folder': folder, 'folders': folders, 'names': names}, headers=O)


def test_folder_inside_the_music_one_and_format_are_saved_and_shown(client, dirs, settings):
    assert save(client, 'Mis videos/TIDAL', '{artist_initials}/{artist}', '({release_year}) {title}').status_code == 200
    assert settings()['general']['video_download_path'] == str(dirs[1] / 'Mis videos' / 'TIDAL')
    assert settings()['formatting']['video_format'] == '{artist_initials}/{artist}/({release_year}) {title}'
    page = client.get('/ajustes?lang=es', headers=O).text
    assert 'value="Mis videos/TIDAL"' in page and 'value="{artist_initials}/{artist}"' in page


@pytest.mark.parametrize('folder, names', [('../fuera', '{title}'), ('C:/x', '{title}'), ('', '{artist}'), ('', '{nope}')])
def test_nothing_outside_the_music_folder_or_without_a_title(client, settings, folder, names):
    assert save(client, folder, names=names).status_code == 400
    assert 'formatting' not in settings()


def test_every_offered_choice_is_good():
    for folders in naming.tidal_videos.FOLDERS:
        for name in naming.tidal_videos.NAMES:
            assert naming.video_split(naming.video_join(folders, name)) == (folders, name)


def test_a_video_job_runs_orpheus_videos(tmp_path):
    queue = JobQueue(['no-abq'], tmp_path / 'm', tmp_path / 'log', tmp_path / 's', tmp_path,
                     recover=lambda *a, **k: None, videos_cmd=[sys.executable, '-c', 'import sys; print("[1/1]", *sys.argv[1:])'])
    job = queue.get(queue.submit('https://tidal.com/artist/1', 'video'))
    for _ in range(100):
        if job.state in ('done', 'failed'):
            break
        time.sleep(0.1)
    queue.close()
    assert (job.state, job.summary) == ('done', '[1/1] videos https://tidal.com/artist/1')


def start(dirs, videos, saved):
    """Start the page with settings that already hold `saved` as the videos folder."""
    data, music = dirs
    path = data / 'config' / 'settings.json'
    path.write_text(json.dumps({'global': {'general': {'video_download_path': str(saved)}}}), encoding='utf-8')
    app = create_app(data_dir=data, music_dir=music, abq_cmd=[sys.executable, '-c', 'pass'],
                     videos_dir=videos, recover=lambda *a, **k: None)
    read = lambda: json.loads(path.read_text(encoding='utf-8'))['global']['general']['video_download_path']
    return TestClient(app, base_url='http://localhost:8765'), read


def test_own_videos_folder_is_the_default(dirs, tmp_path):
    client, read = start(dirs, tmp_path / 'videos', '')
    with client:
        assert read() == str(tmp_path / 'videos')


def test_videos_folder_is_inside_the_own_one(dirs, tmp_path):
    videos = tmp_path / 'videos'
    client, read = start(dirs, videos, videos / 'Old')
    with client as c:
        assert read() == str(videos / 'Old')
        assert 'value="Old"' in c.get('/ajustes?lang=en', headers=O).text
        assert save(c, 'Clips').status_code == 200 and read() == str(videos / 'Clips')
        assert save(c, '').status_code == 200 and read() == str(videos)


def test_without_own_folder_a_path_into_it_is_cleared(dirs):
    client, read = start(dirs, None, Path('/videos') / 'Clips')
    with client:
        assert read() == ''


def test_without_own_folder_nothing_changes(dirs):
    client, read = start(dirs, None, dirs[1] / 'Clips')
    with client:
        assert read() == str(dirs[1] / 'Clips')


@pytest.mark.parametrize('own, saved, expected', [
    (True, '', 'own'), (False, '/lyrics', ''), (False, '.', '.')])
def test_the_lyrics_folder_follows_its_mount(dirs, tmp_path, own, saved, expected):
    data, music = dirs
    path = data / 'config' / 'settings.json'
    path.write_text(json.dumps({'global': {'artist_best_quality': {'lyrics_folder': saved}}}), encoding='utf-8')
    lyrics = tmp_path / 'letras' if own else None
    create_app(data_dir=data, music_dir=music, abq_cmd=['x'], lyrics_dir=lyrics)
    got = json.loads(path.read_text(encoding='utf-8'))['global']['artist_best_quality']['lyrics_folder']
    assert got == (str(lyrics) if expected == 'own' else expected)


def test_a_single_video_link_is_a_video_job_whatever_the_quality(tmp_path):
    queue = JobQueue(['false'], tmp_path, tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                     recover=lambda *a, **k: None, videos_cmd=[sys.executable, '-c', 'print()'])
    try:
        assert queue.get(queue.submit('https://tidal.com/video/562643211', 'hires')).quality == 'video'
        assert queue.get(queue.submit('https://tidal.com/browse/track/1', 'hires')).quality == 'hires'
    finally:
        queue.close()


def test_the_lyrics_result_stays_in_the_summary(tmp_path):
    line = '[lyrics] saved 1 synced (.lrc) + 0 plain (.txt) in /lyrics; 0 already there; 0 with no lyrics anywhere'
    queue = JobQueue([sys.executable, '-c', f'print("Done."); print("  {line}")'], tmp_path, tmp_path / 'logs',
                     tmp_path / 'stage', tmp_path, recover=lambda *a, **k: None)
    try:
        job = queue.get(queue.submit('https://tidal.com/album/1', 'hires'))
        for _ in range(200):
            if job.state in ('done', 'failed'):
                break
            time.sleep(0.05)
        assert job.summary == 'Done.\n' + line
    finally:
        queue.close()


def test_broken_settings_do_not_stop_the_page(dirs, tmp_path):
    data, music = dirs
    (data / 'config' / 'settings.json').write_text('{broken', encoding='utf-8')
    create_app(data_dir=data, music_dir=music, abq_cmd=['x'], videos_dir=tmp_path / 'v', lyrics_dir=tmp_path / 'l')


def test_a_lyrics_folder_that_is_not_there_is_turned_off(dirs, tmp_path):
    data, music = dirs
    path = data / 'config' / 'settings.json'
    path.write_text(json.dumps({'global': {'artist_best_quality': {'lyrics_folder': str(music / 'no-such-folder')}}}), encoding='utf-8')
    create_app(data_dir=data, music_dir=music, abq_cmd=['x'])
    assert json.loads(path.read_text(encoding='utf-8'))['global']['artist_best_quality']['lyrics_folder'] == ''
