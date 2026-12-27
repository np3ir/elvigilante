"""Many links at once: the text of a list, a queue that survives a restart."""
import json
import os
import sys
import time

import pytest

from aio import jobs
from aio.jobs import JobQueue, extract_links

TXT = 'abq https://tidal.com/artist/1\nabq https://tidal.com/artist/2 ; abq https://tidal.com/artist/3\n\nabq https://tidal.com/artist/1\n'
URLS = [f'https://tidal.com/artist/{n}' for n in (1, 2, 3)]
OK = [sys.executable, '-c', 'print("Done.")']
FAIL_2 = [sys.executable, '-c', 'import sys; sys.exit(sys.argv[1].endswith("/2"))']
SLOW = [sys.executable, '-c', 'import time; time.sleep(30)']


@pytest.fixture(autouse=True)
def soon_killed(monkeypatch):
    """Python can swallow a Ctrl+C that arrives while it starts (about 1 in 1600): the kill that follows ends it."""
    monkeypatch.setattr(jobs, 'CANCEL_WAIT', 2)


def queue(tmp_path, cmd):
    return JobQueue(cmd, tmp_path / 'm', tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                    recover=lambda *a, **k: None)


def wait(check):
    for _ in range(200):
        if check():
            return
        time.sleep(0.05)
    raise AssertionError('timed out')


def states(q):
    return [j.state for j in q.list()]


def test_the_links_of_a_list_without_repeats():
    assert extract_links(TXT) == URLS
    assert extract_links('nothing here') == []


def test_all_run_and_a_failure_does_not_stop_the_rest(tmp_path):
    q = queue(tmp_path, FAIL_2)
    try:
        q.submit_many(URLS, 'best')
        wait(lambda: states(q) == ['done', 'failed', 'done'])
        q.list()[1].summary = 'first try'
        assert q.retry_failed() == 1
        wait(lambda: q.list()[1].state == 'failed' and q.list()[1].summary != 'first try')
    finally:
        q.close()


def test_the_queue_is_still_there_after_a_restart(tmp_path):
    q = queue(tmp_path, SLOW)
    q.submit_many(URLS, 'best')
    wait(lambda: states(q)[0] == 'running')
    q.close()
    q = queue(tmp_path, OK)
    try:
        wait(lambda: states(q) == ['done'] * 3)
        assert [j.url for j in q.list()] == URLS
    finally:
        q.close()


def test_cancel_all(tmp_path):
    q = queue(tmp_path, SLOW)
    try:
        q.submit_many(URLS, 'best')
        q.cancel_all()
        wait(lambda: states(q) == ['cancelled'] * 3)
    finally:
        q.close()


def test_a_new_list_starts_a_new_count(tmp_path):
    q = queue(tmp_path, OK)
    try:
        q.submit_many(URLS[:2], 'best')
        wait(lambda: states(q) == ['done'] * 2)
        q.submit_many(URLS, 'best')
        assert len(q.list()) == 3
    finally:
        q.close()


def test_commas_between_links_and_trailing_ones():
    assert extract_links(f'{URLS[0]},{URLS[1]}, {URLS[0]},') == URLS[:2]
    assert extract_links('https://x.com/a?b=1,2') == ['https://x.com/a?b=1,2']


def test_a_retried_job_keeps_its_place_at_the_end_after_a_restart(tmp_path):
    q = queue(tmp_path, [sys.executable, '-c',
                         'import sys,time; u=sys.argv[1]; u.endswith("/1") and sys.exit(1); time.sleep(30)'])
    q.submit_many(URLS, 'best')
    wait(lambda: states(q)[:2] == ['failed', 'running'])
    assert q.retry_failed() == 1
    assert states(q)[-1] == 'queued'            # listed in the order they will run
    q.close()
    q = queue(tmp_path, SLOW)
    try:
        wait(lambda: 'running' in states(q))
        assert [j.url for j in q.list()] == [URLS[1], URLS[2], URLS[0]]
    finally:
        q.cancel_all()
        q.close()


def test_single_links_do_not_pile_up_for_ever(tmp_path):
    q = queue(tmp_path, OK)
    try:
        for n in range(25):
            q.submit(f'https://tidal.com/artist/{n}', 'best')
            wait(lambda: states(q)[-1] == 'done')
        assert len(q.list()) == 21
    finally:
        q.close()


@pytest.mark.parametrize('limit, together', [(1, 1), (2, 2), (9, 4)])
def test_as_many_at_once_as_chosen(tmp_path, limit, together):
    q = JobQueue(SLOW, tmp_path / 'm', tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                 recover=lambda *a, **k: None, parallel=lambda: limit)
    try:
        q.submit_many([f'https://tidal.com/artist/{n}' for n in range(6)], 'best')
        wait(lambda: states(q).count('running') == together)
        time.sleep(0.4)
        assert states(q).count('running') == together
        q.cancel(q.list()[0].id)                 # only that one stops; the next takes its place
        wait(lambda: states(q)[0] == 'cancelled' and states(q).count('running') == together)
    finally:
        q.cancel_all()
        wait(lambda: states(q) == ['cancelled'] * 6)
        q.close()


def test_the_folder_another_run_is_creating_survives(tmp_path):
    from utils.stage_publish import recover_leftovers
    (tmp_path / 'stage' / 'new').mkdir(parents=True)
    old = tmp_path / 'stage' / 'old'
    old.mkdir()
    os.utime(old, (time.time() - 600,) * 2)
    recover_leftovers(str(tmp_path / 'stage'), str(tmp_path / 'music'), str(tmp_path), log=lambda *a: None)
    assert (tmp_path / 'stage' / 'new').is_dir() and not old.exists()


def test_one_broken_download_does_not_stop_the_queue(tmp_path):
    asked = []

    def services():
        asked.append(1)
        if len(asked) == 1:
            raise TypeError('bad settings')

    q = JobQueue(OK, tmp_path / 'm', tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                 recover=lambda *a, **k: None, services=services)
    try:
        q.submit_many(['https://tidal.com/album/1', 'https://tidal.com/album/2'], 'best')
        wait(lambda: states(q) == ['failed', 'done'])
    finally:
        q.close()


def test_the_queue_can_be_reordered_and_has_no_repeats(tmp_path):
    q = JobQueue(SLOW, tmp_path / 'm', tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                 recover=lambda *a, **k: None)
    link = 'https://tidal.com/album/{}'.format
    try:
        ids = q.submit_many([link(n) for n in range(4)], 'best')
        wait(lambda: states(q)[0] == 'running')
        order = lambda: [j.url[-1] for j in q.list()]
        assert q.first(ids[3]) and order() == ['0', '3', '1', '2']
        assert not q.first(ids[0])                                   # running: nothing to move
        assert q.submit_many([link(1)], 'best') == [ids[1]] and order() == ['0', '3', '1', '2']
        q.submit_many([link(2), link(9), link(9)], 'best', first=True)   # a repeat moves up, once
        assert order() == ['0', '2', '9', '3', '1']
    finally:
        q.cancel_all()
        q.close()


def test_the_page_says_what_was_already_queued(tmp_path):
    from fastapi.testclient import TestClient
    from aio.app import create_app
    head = {'Host': 'localhost', 'Origin': 'http://localhost'}
    with TestClient(create_app(data_dir=tmp_path / 'data', music_dir=tmp_path, abq_cmd=SLOW)) as client:
        post = lambda path, body=None: client.post(path, json=body, headers=head)
        first = post('/api/jobs', {'url': 'https://tidal.com/album/1 https://tidal.com/album/2'}).json()
        assert first['repeated'] == 0
        assert post('/api/jobs', {'url': 'https://tidal.com/album/2', 'first': True}).json()['repeated'] == 1
        assert post('/api/jobs/nope/first').status_code == 409
        post('/api/jobs/cancel-all')


def test_no_repeats_after_a_retry_or_an_old_list(tmp_path):
    import json
    link = 'https://tidal.com/album/{}'.format
    rows = [{'id': i, 'url': link(u), 'quality': 'best', 'state': s}
            for i, u, s in (('a', 1, 'running'), ('b', 2, 'queued'), ('c', 2, 'queued'), ('d', 1, 'failed'))]
    (tmp_path / 'queue.json').write_text(json.dumps({'jobs': rows}), encoding='utf-8')
    q = JobQueue(SLOW, tmp_path / 'm', tmp_path / 'logs', tmp_path / 'stage', tmp_path,
                 recover=lambda *a, **k: None)
    try:
        assert sorted(j.id for j in q.list()) == ['a', 'b', 'd']
        assert q.retry_failed() == 0             # link 1 is already going
    finally:
        q.cancel_all()
        q.close()


def test_finished_cards_can_be_taken_off_the_list(tmp_path):
    q = queue(tmp_path, [sys.executable, '-c',
                         'import sys,time; u=sys.argv[1]; u.endswith("/0") and print("Done.") or u.endswith("/1") and sys.exit(1) or u.endswith("/2") and time.sleep(30)'])
    try:
        ids = q.submit_many([f'https://tidal.com/album/{n}' for n in range(4)], 'best')
        wait(lambda: states(q) == ['done', 'failed', 'running', 'queued'])
        assert not q.remove(ids[2]) and not q.remove(ids[3])      # still to be downloaded
        assert q.clear_done() == 1 and states(q) == ['failed', 'running', 'queued']
        assert q.remove(ids[1]) and states(q) == ['running', 'queued']
        assert [r['id'] for r in json.loads(q.queue_file.read_text(encoding='utf-8'))['jobs']] == ids[2:]
    finally:
        q.cancel_all()
        q.close()


def test_cancel_all_writes_the_list_once_however_long_it_is(tmp_path, monkeypatch):
    q = queue(tmp_path, SLOW)
    try:
        q.submit_many([f'https://tidal.com/playlist/{n}' for n in range(3000)], 'best')
        wait(lambda: states(q)[0] == 'running')
        saves = []
        monkeypatch.setattr(q, '_save', lambda real=q._save: (saves.append(1), real()))
        started = time.monotonic()
        q.cancel_all()
        assert time.monotonic() - started < 5 and len(saves) < 10      # not one per link
        wait(lambda: states(q) == ['cancelled'] * 3000)
    finally:
        q.close()
