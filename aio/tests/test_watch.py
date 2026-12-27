import json
import sqlite3
import sys
import time

import pytest
from fastapi.testclient import TestClient

from aio import watch
from aio.app import create_app

HEAD = {'Host': 'localhost', 'Origin': 'http://localhost'}
LIST = 'https://tidal.com/playlist/abc'


def test_only_playlists_and_artists_can_be_watched():
    assert watch.parse(LIST + '/?u=1') == (LIST, 'playlist')
    assert watch.parse('https://open.qobuz.com/interpreter/9')[1] == 'artist'
    for bad in ('https://tidal.com/album/1', 'https://example.com/playlist/1', 'tidal.com/playlist/1'):
        with pytest.raises(ValueError):
            watch.parse(bad)


def test_the_first_look_takes_note_and_later_ones_report_the_new(tmp_path):
    store = watch.Store(tmp_path / 'watch.db')
    store.add(LIST)
    assert store.new_items(LIST, {'1': 'a'}) == {}
    store.done(LIST, 'My list', {'1': 'a'}, 0, time.time())
    assert store.new_items(LIST, {'1': 'a', '2': 'b'}) == {'2': 'b'}
    assert store.due(time.time()) == []                        # checked a moment ago
    assert store.due(time.time() + watch.CHECK_EVERY + 1) == [LIST]


def test_tidmon_history_comes_along_and_artists_start_paused(tmp_path):
    old = sqlite3.connect(tmp_path / 'tidmon.db')
    old.executescript("""
        CREATE TABLE monitored_playlists(uuid TEXT, name TEXT, service TEXT);
        CREATE TABLE playlist_items(playlist_uuid TEXT, item_id TEXT, isrc TEXT);
        CREATE TABLE artists(artist_id INTEGER, artist_name TEXT);
        CREATE TABLE artist_albums(artist_id INTEGER, album_id INTEGER);
        INSERT INTO monitored_playlists VALUES('abc', 'Tidal one', 'tidal'), ('spotify:XY', 'Spot', 'spotify'),
            ('applemusic:us/pl.a', 'Apple', 'applemusic');
        INSERT INTO playlist_items VALUES('abc', '1', ''), ('spotify:XY', 'q', '');
        INSERT INTO artists VALUES(5, 'Someone');
        INSERT INTO artist_albums VALUES(5, 70);""")
    old.commit()
    old.close()
    store = watch.Store(tmp_path / 'watch.db')
    assert store.import_tidmon(tmp_path / 'tidmon.db') == {'added': 4}
    assert [i['url'] for i in store.page('playlist', 'Apple')['items']] == ['https://music.apple.com/us/playlist/list/pl.a']
    assert store.new_items(LIST, {'1': 'a', '2': 'b'}) == {'2': 'b'}
    assert store.new_items('https://open.spotify.com/playlist/XY', {'q': 'a'}) == {}
    assert store.new_items('https://tidal.com/artist/5', {'70': 'a', '71': 'b'}) == {'71': 'b'}
    assert store.page('artist')['items'][0]['paused'] == 1
    assert 'https://tidal.com/artist/5' not in store.due(time.time())


def test_a_check_queues_only_what_is_new(tmp_path):
    items = tmp_path / 'items.json'
    check = tmp_path / 'check.py'
    check.write_text('import json,sys\n'
                     f'items = json.load(open({str(items)!r}))\n'
                     'for url in json.load(sys.stdin):\n'
                     '    print(json.dumps({"url": url, "name": "L", "items": items}), flush=True)\n')
    items.write_text(json.dumps({'1': 'https://tidal.com/browse/track/1'}))
    app = create_app(data_dir=tmp_path / 'data', music_dir=tmp_path, abq_cmd=[sys.executable, '-c', 'pass'],
                     check_cmd=[sys.executable, str(check)], recover=lambda *a, **k: None)
    with TestClient(app, base_url='http://localhost') as client:
        def checked():
            for _ in range(200):
                if not app.state.watcher.running:
                    return client.get('/api/watch').json()
                time.sleep(0.05)
        assert client.post('/api/watch', json={'url': LIST}, headers=HEAD).status_code == 200
        assert checked()['items'][0]['name'] == 'L'
        assert client.get('/api/jobs').json()['jobs'] == []
        items.write_text(json.dumps({'1': 'https://tidal.com/browse/track/1', '2': 'https://tidal.com/browse/track/2'}))
        assert app.state.watcher.start([LIST])
        assert checked()['items'][0]['found'] == 1
        assert [j['url'] for j in client.get('/api/jobs').json()['jobs']] == ['https://tidal.com/browse/track/2']
        assert client.get('/vigilados').status_code == 200
        many = client.post('/api/watch', json={'url': LIST + '2\nabq https://tidal.com/artist/3 ; https://tidal.com/album/1'}, headers=HEAD)
        assert many.json() == {'urls': [LIST + '2', 'https://tidal.com/artist/3'], 'bad': 1}
        out = client.get('/api/watch/export?kind=artist')
        assert out.text == 'https://tidal.com/artist/3\n' and 'artists.txt' in out.headers['content-disposition']
        assert client.post('/api/watch', json={'url': 'https://tidal.com/album/1'}, headers=HEAD).status_code == 400


class FakeQueue:
    def __init__(self):
        self.asked = []

    def submit_many(self, urls, quality, fmt='flac'):
        self.asked.append((fmt, urls))


TRACKS = ['https://tidal.com/browse/track/2', 'https://www.deezer.com/track/3']


@pytest.mark.parametrize('fmt, asked', [
    ('flac', [('flac', TRACKS)]),
    ('mp3', [('mp3', TRACKS)]),
    # not everything has an Atmos mix, and only TIDAL gives it: the FLAC comes too, so nothing is lost
    ('atmos', [('flac', TRACKS), ('atmos', TRACKS[:1])])])
def test_what_is_new_comes_in_the_format_of_settings_and_only_once(tmp_path, fmt, asked):
    queue, chosen = FakeQueue(), ['flac']
    store = watch.Store(tmp_path / 'watch.db')
    watcher = watch.Watcher(store, [sys.executable, '-c', 'pass'], queue, lambda: 'best', lambda: chosen[0])
    store.add(LIST)
    old = {'1': 'https://tidal.com/browse/track/1'}
    watcher._take({'url': LIST, 'items': old})
    chosen[0] = fmt                                    # changing it does not ask again for what was there
    watcher._take({'url': LIST, 'items': old})
    assert queue.asked == []
    now = dict(old, **{'2': TRACKS[0], '3': TRACKS[1]})
    watcher._take({'url': LIST, 'items': now})
    watcher._take({'url': LIST, 'items': now})
    assert queue.asked == asked
    watcher.close()


def test_the_artists_of_a_playlist_leave_out_those_already_watched(tmp_path):
    check = tmp_path / 'check.py'
    check.write_text('import json,sys\n'
                     'asked = json.load(sys.stdin)\n'
                     'if isinstance(asked, dict):\n'
                     '    print(json.dumps({"artists": [\n'
                     '        {"url": "https://tidal.com/artist/1", "name": "Old", "count": 3},\n'
                     '        {"url": "https://tidal.com/artist/2", "name": "New", "count": 1}]}))\n')
    watcher = watch.Watcher(watch.Store(tmp_path / 'watch.db'), [sys.executable, str(check)], None, lambda: 'best')
    watcher.store.add('https://www.deezer.com/artist/9', 'OLD')       # same artist, other service
    assert [a['name'] for a in watcher.artists_of(LIST)] == ['New']
    assert watcher.store.page('artist')['totals']['artist'] == 1       # nothing was added by itself
    with pytest.raises(ValueError):
        watcher.artists_of('https://tidal.com/artist/1')
    watcher.close()


def test_links_added_during_a_check_are_looked_at_right_after(tmp_path):
    check = tmp_path / 'check.py'
    check.write_text('import json,sys,time\n'
                     'for url in json.load(sys.stdin):\n'
                     '    time.sleep(0.3)\n'
                     '    print(json.dumps({"url": url, "items": {"1": "x"}}), flush=True)\n')
    watcher = watch.Watcher(watch.Store(tmp_path / 'watch.db'), [sys.executable, str(check)], None, lambda: 'best')
    first, second = watcher.store.add(LIST), watcher.store.add(LIST + '2')
    assert watcher.start([first])
    assert not watcher.start([second])
    for _ in range(100):
        if all(i['checked'] for i in watcher.store.page('playlist')['items']):
            break
        time.sleep(0.05)
    assert all(i['checked'] for i in watcher.store.page('playlist')['items'])
    watcher.close()


def test_what_was_never_read_is_picked_up_again_after_a_restart(tmp_path):
    check = tmp_path / 'check.py'
    check.write_text('import json,sys\n'
                     'for url in json.load(sys.stdin):\n'
                     '    print(json.dumps({"url": url, "items": {"1": "x"}}), flush=True)\n')
    store = watch.Store(tmp_path / 'watch.db')
    store.add(LIST)
    watcher = watch.Watcher(store, [sys.executable, str(check)], None, lambda: 'best')
    for _ in range(100):
        if not store.unread():
            break
        time.sleep(0.05)
    assert store.unread() == []
    watcher.close()


def test_paused_or_removed_links_are_left_alone(tmp_path):
    store = watch.Store(tmp_path / 'watch.db')
    store.add(LIST)
    store.pause(LIST, True)
    assert store.due(time.time(), [LIST]) == []
    store.remove(LIST)
    store.done(LIST, 'L', {'1': 'a'}, 0, time.time())         # its check was still going
    store.add(LIST)
    assert store.new_items(LIST, {'2': 'b'}) == {}             # a first look again, nothing kept


def test_the_same_name_on_the_same_service_is_another_artist(tmp_path):
    store = watch.Store(tmp_path / 'watch.db')
    store.add('https://tidal.com/artist/1', 'Adela')
    other = {'url': 'https://tidal.com/artist/2', 'name': 'ADELA'}
    assert store.not_watched([other, {'url': 'https://www.deezer.com/artist/9', 'name': 'Adela'}]) == [other]


def test_the_daily_check_runs_once_a_day(tmp_path):
    watcher = watch.Watcher(watch.Store(tmp_path / 'watch.db'), [sys.executable, '-c', 'pass'], None, lambda: 'best')
    asked = []
    watcher.start = lambda urls=None: asked.append(urls) or True
    watcher.daily()
    watcher.daily()
    assert len(asked) == 1
    watcher.store.set('daily_at', str(time.time() - watch.CHECK_EVERY - 1))
    watcher.daily()
    assert len(asked) == 2
    watcher.close()


def test_a_checker_that_dies_is_said_and_forgotten_after_a_good_run(tmp_path):
    store = watch.Store(tmp_path / 'watch.db')
    watcher = watch.Watcher(store, [sys.executable, '-c', 'import sys; sys.stdin.read(); sys.exit(3)'], None, lambda: 'best')
    store.add(LIST)
    for expected, cmd in ((True, None), (False, [sys.executable, '-c', 'import sys; sys.stdin.read()'])):
        watcher.check_cmd = cmd or watcher.check_cmd
        assert watcher.start([LIST])
        for _ in range(200):
            if not watcher.running:
                break
            time.sleep(0.05)
        assert bool(store.get('last_error')) is expected
    watcher.close()


def test_qobuz_interpreter_links_are_read_as_artists():
    import watch_check
    assert watch_check.read_link(None, 'https://www.qobuz.com/us-en/interpreter/someone/9') == ('qobuz', 'artist', '9')
