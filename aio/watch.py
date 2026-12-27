"""Watched playlists and artists: what has been seen, what is new, when to look again.

The list lives in watch.db. Reading the services is watch_check.py's job (its own
process, like abq); whatever it finds that was not there before goes to the queue.

  python -m aio.watch import <tidmon.db>     bring over a tidmon watch list
"""
import json
import re
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

CHECK_EVERY = 20 * 3600       # "daily", with room for the computer being switched on a bit earlier
ARTISTS_PER_RUN = 300         # thousands of artists in one go gets an account blocked
PLAYLIST_LINKS = {'tidal': 'https://tidal.com/playlist/{}', 'spotify': 'https://open.spotify.com/playlist/{}',
                  'deezer': 'https://www.deezer.com/playlist/{}',
                  'applemusic': 'https://music.apple.com/us/playlist/list/{}'}

SCHEMA = """
CREATE TABLE IF NOT EXISTS watched(url TEXT PRIMARY KEY, kind TEXT, name TEXT DEFAULT '',
  paused INTEGER DEFAULT 0, checked REAL DEFAULT 0, found INTEGER DEFAULT 0, error TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS seen(url TEXT, item TEXT, PRIMARY KEY(url, item)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def parse(url: str):
    """(url without its extras, 'playlist' | 'artist'); ValueError for anything else."""
    parts = urlsplit((url or '').strip())
    host = parts.netloc.lower()
    known = any(host == h or host.endswith('.' + h) for h in
                ('tidal.com', 'qobuz.com', 'deezer.com', 'spotify.com', 'music.apple.com'))
    kind = next((k for k in ('playlist', 'artist', 'interpreter') if re.search(rf'/{k}/[^/]', parts.path)), None)
    if parts.scheme not in ('http', 'https') or not known or not kind:
        raise ValueError('not a playlist or artist link')
    return f'https://{host}{parts.path.rstrip("/")}', 'artist' if kind == 'interpreter' else kind


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)

    def _db(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None, uri=True)
        return closing(db)          # autocommit; one short connection per call, so any thread may use it

    def add(self, url: str, name: str = '') -> str:
        url, kind = parse(url)
        with self._db() as db:
            db.execute('INSERT OR IGNORE INTO watched(url, kind, name) VALUES(?, ?, ?)', (url, kind, name[:200]))
        return url

    def not_watched(self, artists: list[dict]) -> list[dict]:
        """Leaves out those already watched, by link, or by name on another service.
        Two artists of one service with the same name are two artists."""
        with self._db() as db:
            rows = db.execute("SELECT url, name FROM watched WHERE kind='artist'").fetchall()
        urls, names = {r[0] for r in rows}, {}
        for url, name in rows:
            names.setdefault((name or '').casefold(), set()).add(urlsplit(url).netloc)
        return [a for a in artists if a['url'] not in urls
                and not names.get(a['name'].casefold(), set()) - {urlsplit(a['url']).netloc}]

    def remove(self, url: str):
        with self._db() as db:
            db.execute('DELETE FROM watched WHERE url=?', (url,))
            db.execute('DELETE FROM seen WHERE url=?', (url,))

    def pause(self, url: str, paused: bool):
        with self._db() as db:
            db.execute('UPDATE watched SET paused=? WHERE url=?', (int(paused), url))

    def page(self, kind: str, search: str = '', offset: int = 0, limit: int = 100) -> dict:
        like = '%' + search.strip() + '%'
        where = 'FROM watched WHERE kind=? AND (name LIKE ? OR url LIKE ?)'
        with self._db() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(f'SELECT url, name, paused, checked, found, error {where} '
                              'ORDER BY name COLLATE NOCASE, url LIMIT ? OFFSET ?',
                              (kind, like, like, limit, max(offset, 0))).fetchall()
            matching = db.execute(f'SELECT COUNT(*) {where}', (kind, like, like)).fetchone()[0]
            totals = dict(db.execute('SELECT kind, COUNT(*) FROM watched GROUP BY kind').fetchall())
        return {'items': [dict(r) for r in rows], 'matching': matching,
                'totals': {'playlist': totals.get('playlist', 0), 'artist': totals.get('artist', 0)}}

    def links(self, kind: str) -> list[str]:
        with self._db() as db:
            return [r[0] for r in db.execute('SELECT url FROM watched WHERE kind=? '
                                             'ORDER BY name COLLATE NOCASE, url', (kind,))]

    def due(self, now: float, urls=None) -> list[str]:
        """Longest unchecked first: every playlist that is due, and a batch of artists."""
        with self._db() as db:
            if urls:
                marks = ','.join('?' * len(urls))
                return [r[0] for r in db.execute(f'SELECT url FROM watched WHERE paused=0 AND url IN ({marks})',
                                                 list(urls))]
            query = 'SELECT url FROM watched WHERE kind=? AND paused=0 AND checked<? ORDER BY checked LIMIT ?'
            return [r[0] for kind, limit in (('playlist', -1), ('artist', ARTISTS_PER_RUN))
                    for r in db.execute(query, (kind, now - CHECK_EVERY, limit))]

    def unread(self) -> list[str]:
        """Never looked at: a restart can cut the first look short."""
        with self._db() as db:
            query = 'SELECT url FROM watched WHERE kind=? AND paused=0 AND checked=0 LIMIT ?'
            return [r[0] for kind, limit in (('playlist', -1), ('artist', ARTISTS_PER_RUN))
                    for r in db.execute(query, (kind, limit))]

    def watched(self, url: str) -> bool:
        with self._db() as db:
            return db.execute('SELECT 1 FROM watched WHERE url=?', (url,)).fetchone() is not None

    def new_items(self, url: str, items: dict) -> dict:
        """What was not there before. The very first look at a link only takes note."""
        with self._db() as db:
            seen = {r[0] for r in db.execute('SELECT item FROM seen WHERE url=?', (url,))}
            checked = db.execute('SELECT checked FROM watched WHERE url=?', (url,)).fetchone()
        if not seen and not (checked and checked[0]):
            return {}
        return {item: link for item, link in items.items() if item not in seen}

    def done(self, url: str, name: str, items, found: int, now: float):
        """Call once the new ones are safely in the queue."""
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM watched WHERE url=?', (url,)).fetchone():
                db.execute('ROLLBACK')            # removed meanwhile: leave nothing behind
                return
            db.executemany('INSERT OR IGNORE INTO seen VALUES(?, ?)', ((url, str(i)) for i in items))
            db.execute("UPDATE watched SET name=COALESCE(NULLIF(?, ''), name), checked=?, found=?, error='' "
                       'WHERE url=?', (name, now, found, url))
            db.execute('COMMIT')

    def failed(self, url: str, error: str, now: float):
        with self._db() as db:
            db.execute('UPDATE watched SET error=?, checked=CASE WHEN checked=0 THEN 0 ELSE ? END WHERE url=?',
                       (error[:300], now, url))

    def get(self, key: str, default=''):
        with self._db() as db:
            row = db.execute('SELECT value FROM meta WHERE key=?', (key,)).fetchone()
        return row[0] if row else default

    def set(self, key: str, value: str):
        with self._db() as db:
            db.execute('INSERT OR REPLACE INTO meta VALUES(?, ?)', (key, value))

    def import_tidmon(self, path: Path) -> dict:
        """Playlists and artists with everything tidmon had already seen. Artists come in
        paused: the daily job never checked them, so years of albums would look new."""
        source = Path(path).resolve().as_uri() + '?mode=ro'
        with self._db() as db:
            db.execute('ATTACH DATABASE ? AS t', (source,))
            db.execute('BEGIN')
            before = db.execute('SELECT COUNT(*) FROM watched').fetchone()[0]
            lists = db.execute('SELECT uuid, name, service FROM t.monitored_playlists').fetchall()
            for key, name, service in lists:
                service = service or 'tidal'
                if service not in PLAYLIST_LINKS:
                    continue
                url = PLAYLIST_LINKS[service].format(key.split(':', 1)[-1].split('/')[-1])   # Apple: "us/pl.x"
                db.execute("INSERT OR IGNORE INTO watched(url, kind, name) VALUES(?, 'playlist', ?)", (url, name or ''))
                db.execute('INSERT OR IGNORE INTO seen SELECT ?, item_id FROM t.playlist_items '
                           'WHERE playlist_uuid=?', (url, key))
            link = "'https://tidal.com/artist/' || artist_id"
            db.execute(f"INSERT OR IGNORE INTO watched(url, kind, name, paused) "
                       f"SELECT {link}, 'artist', artist_name, 1 FROM t.artists")
            db.execute(f'INSERT OR IGNORE INTO seen SELECT {link}, album_id FROM t.artist_albums')
            added = db.execute('SELECT COUNT(*) FROM watched').fetchone()[0] - before
            db.execute('COMMIT')
        return {'added': added}


class Watcher:
    """One check at a time, in the background; once a day when the owner switched it on."""

    def __init__(self, store: Store, check_cmd, queue, quality, fmt=lambda: 'flac', env=None, log: Path | None = None):
        self.store, self.check_cmd, self.queue = store, list(check_cmd), queue
        self.quality, self.fmt, self.env, self.log = quality, fmt, env, log
        self.running, self.done_now, self.total = False, 0, 0
        self._lock = threading.Lock()
        self._asking = threading.Lock()       # one playlist at a time is read for its artists
        self._waiting = []                    # links asked for while a check was running
        self._closed = threading.Event()
        self._proc = None
        threading.Thread(target=self._daily, daemon=True).start()
        unread = store.unread()
        if unread:
            self.start(unread)

    def start(self, urls=None) -> bool:
        with self._lock:
            if self.running:
                self._waiting += urls or []   # they get their first look right after
                return False
            due = self.store.due(time.time(), urls)
            if not due:
                return False
            self.running, self.done_now, self.total = True, 0, len(due)
        threading.Thread(target=self._run, args=(due,), daemon=True).start()
        return True

    def artists_of(self, url: str) -> list[dict]:
        url, kind = parse(url)
        if kind != 'playlist':
            raise ValueError('not a playlist link')
        try:
            with self._asking:
                out = subprocess.run(self.check_cmd, input=json.dumps({'artists': url}), capture_output=True,
                                     text=True, encoding='utf-8', errors='replace', timeout=600,
                                     env=self.env() if self.env else None).stdout
            result = json.loads(next(line for line in reversed(out.splitlines()) if line.startswith('{')))
        except (OSError, subprocess.TimeoutExpired, StopIteration) as e:
            raise RuntimeError(str(e) or 'no answer') from e
        if 'artists' not in result:
            raise RuntimeError(result.get('error') or 'no answer')
        return self.store.not_watched(result['artists'])

    def close(self):
        with self._lock:                      # a check being started is seen here, or sees _closed
            self._closed.set()
            if self._proc and self._proc.poll() is None:
                self._proc.kill()
                self.store.set('daily_at', '0')   # cut short: again when the program is back

    def _daily(self):
        while not self._closed.wait(600):
            if self.store.get('daily') == '1':
                self.daily()

    def daily(self):
        """One run a day, so a long list of artists is spread over the days."""
        if time.time() - float(self.store.get('daily_at', '0')) >= CHECK_EVERY and self.start():
            self.store.set('daily_at', str(time.time()))

    def _run(self, due):
        try:
            with open(self.log or (self.store.path.parent / 'watch.log'), 'w', encoding='utf-8') as log:
                with self._lock:
                    if self._closed.is_set():
                        return
                    self._proc = subprocess.Popen(self.check_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                  stderr=log, text=True, encoding='utf-8', errors='replace',
                                                  env=self.env() if self.env else None)
                self._proc.stdin.write(json.dumps(due))
                self._proc.stdin.close()
                for line in self._proc.stdout:
                    if line.startswith('{'):
                        self._take(json.loads(line))
                    else:
                        log.write(line)
                code = self._proc.wait()
                if not self._closed.is_set():
                    self.store.set('last_error', f'watch_check: {code} (watch.log)' if code else '')
        except (OSError, ValueError, sqlite3.Error) as e:
            self.store.set('last_error', str(e)[:300])
        finally:
            with self._lock:
                self.running, waiting, self._waiting = False, self._waiting, []
            if waiting and not self._closed.is_set():
                self.start(waiting)

    def _take(self, result: dict):
        url, now = result.get('url'), time.time()
        if self._closed.is_set() or not url:
            return
        self.done_now += 1
        if not self.store.watched(url):   # removed while it was being read
            return
        items = result.get('items')
        if not items:                     # an empty answer must never make everything look new next time
            self.store.failed(url, result.get('error') or 'empty', now)
            return
        new = self.store.new_items(url, items)
        if new:
            links, fmt = list(new.values()), self.fmt()
            # Only TIDAL gives Atmos, and not for every song: the FLAC comes too, so nothing is lost.
            self.queue.submit_many(links, self.quality(), fmt='flac' if fmt == 'atmos' else fmt)
            tidal = [u for u in links if 'tidal.com/' in u]
            if fmt == 'atmos' and tidal:
                self.queue.submit_many(tidal, self.quality(), fmt=fmt)
        self.store.done(url, result.get('name') or '', items, len(new), now)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'import':
        sys.exit(__doc__)
    import os
    data = Path(os.environ.get('AIO_DATA_DIR', '/data'))
    print(Store(data / 'config' / 'watch.db').import_tidmon(sys.argv[2]))
