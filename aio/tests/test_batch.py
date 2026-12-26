"""Many links at once: the text of a list, a queue that survives a restart."""
import sys
import time

from aio.jobs import JobQueue, extract_links

TXT = 'abq https://tidal.com/artist/1\nabq https://tidal.com/artist/2 ; abq https://tidal.com/artist/3\n\nabq https://tidal.com/artist/1\n'
URLS = [f'https://tidal.com/artist/{n}' for n in (1, 2, 3)]
OK = [sys.executable, '-c', 'print("Done.")']
FAIL_2 = [sys.executable, '-c', 'import sys; sys.exit(sys.argv[1].endswith("/2"))']
SLOW = [sys.executable, '-c', 'import time; time.sleep(30)']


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
        assert q.retry_failed() == 1
        wait(lambda: states(q) == ['done', 'failed', 'done'])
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
