import json
import sys
import time

import pytest

from aio import naming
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
