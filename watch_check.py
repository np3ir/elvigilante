"""Read watched playlists and artists: a JSON list of links on stdin, one JSON line per
link on stdout as {"url", "name", "items": {id: download link}} or {"url", "error"}.
Reuses abq's service sessions and pagination; anything else printed goes to stderr."""
import contextlib
import json
import sys
import time

import artist_best_quality as abq


def _rows(page_of, size):
    """Every row of a paged listing; page_of(offset) returns the rows from there."""
    out, offset = [], 0
    while True:
        rows = page_of(offset)
        out += rows
        if len(rows) < size:
            return out
        offset += len(rows)


def _tidal_items(session, path, **params):
    out, offset, total = [], 0, 1
    while offset < total:
        page = session._get(path, {'offset': offset, 'limit': 100, **params})
        rows = page.get('items') or []
        if not rows:
            break
        total = page.get('totalNumberOfItems', 0)
        out += [r.get('item', r) for r in rows]
        offset += len(rows)
    return out


def playlist(core, service, pid):
    """(name, track ids)."""
    if service == 'applemusic':
        return '', [s['id'] for s in abq._apple_playlist_songs(abq._apple_api(core), pid)]
    if service == 'spotify':
        info = core.module('spotify').get_playlist_info(pid)
        return info.name, [getattr(t, 'id', t) for t in info.tracks]
    s = core.session(service)
    if service == 'tidal':
        name = (s.get_playlist(pid) or {}).get('title')
        return name, [t['id'] for t in _tidal_items(s, f'playlists/{pid}/items') if t.get('isrc')]
    if service == 'qobuz':
        head = s.get_playlist(pid, limit=500, offset=0)
        rows = _rows(lambda o: (s.get_playlist(pid, limit=500, offset=o).get('tracks') or {}).get('items') or [], 500)
        return head.get('name'), [t['id'] for t in rows]
    rows = _rows(lambda o: (s.get_playlist(pid, 500, o).get('SONGS') or {}).get('data') or [], 500)
    info = s.get_playlist(pid, 1, 0).get('DATA') or {}
    return info.get('TITLE'), [t['SNG_ID'] for t in rows]


def artist(core, service, aid):
    """(name, album ids)."""
    if service == 'tidal':
        s = core.session(service)
        path = f'artists/{aid}/albums'
        albums = _tidal_items(s, path) + _tidal_items(s, path, filter='EPSANDSINGLES')
        return abq.artist_name_of(core, service, aid), [a['id'] for a in albums]
    info = core.module(service).get_artist_info(aid, False)
    return info.name, [a.get('id') if isinstance(a, dict) else getattr(a, 'id', a) for a in info.albums]


def download_url(service, kind, i):
    if service == 'spotify':                       # abq has no track_url for it: Spotify is never a source
        return f'https://open.spotify.com/{kind}/{i}'
    url = abq.track_url(service, i)
    return url if kind == 'track' else url.replace('/track/', '/album/').replace('/song/', '/album/')


def look(core, url):
    pid = abq._apple_playlist_id(url) if 'music.apple.com' in url else None
    service, kind, mid = ('applemusic', 'playlist', pid) if pid else abq.parse_media_url(url)
    if service == 'applemusic' and not abq._apple_api(core):
        raise RuntimeError('Apple Music: not signed in')
    if kind == 'playlist':
        name, ids = playlist(core, service, mid)
        item = 'track'
    else:
        name, ids = artist(core, service, mid)
        item = 'album'
    return name or '', {str(i): download_url(service, item, i) for i in ids if i}


def main():
    urls, out = json.load(sys.stdin), sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        core = abq.Core()
        for url in urls:
            try:
                name, items = look(core, url)
                result = {'url': url, 'name': name, 'items': items}
            except (Exception, SystemExit) as e:
                result = {'url': url, 'error': str(e) or type(e).__name__}
            print(json.dumps(result), file=out, flush=True)
            time.sleep(0.5)          # a steady pace: the services block bursts


if __name__ == '__main__':
    main()
