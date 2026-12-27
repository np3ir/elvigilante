"""Read watched playlists and artists: a JSON list of links on stdin, one JSON line per
link on stdout as {"url", "name", "items": {id: download link}} or {"url", "error"}.
Given {"artists": playlist link} instead, one line {"artists": [{url, name, count}]}.
Reuses abq's service sessions and pagination; anything else printed goes to stderr."""
import contextlib
import json
import sys
import time

import artist_best_quality as abq


LINK_TIMEOUT = 600          # a playlist of thousands of songs takes minutes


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
    """(name, [(track id, [(artist id, artist name)])])."""
    if service == 'applemusic':
        return '', [(s['id'], []) for s in abq._apple_playlist_songs(abq._apple_api(core), pid)]
    if service == 'spotify':
        info = core.module('spotify').spotify_api.get_playlist_info(pid)
        rows = [r.get('track') or {} for r in info['tracks']['items']]
        return info.get('name'), [(t['id'], [(a.get('id'), a.get('name')) for a in t.get('artists') or []])
                                  for t in rows if t.get('id') and t.get('type') != 'episode']
    s = core.session(service)
    if service == 'tidal':
        name = (s.get_playlist(pid) or {}).get('title')
        return name, [(t['id'], [(a.get('id'), a.get('name')) for a in t.get('artists') or []])
                      for t in _tidal_items(s, f'playlists/{pid}/items') if t.get('isrc')]
    if service == 'qobuz':
        head = s.get_playlist(pid, limit=500, offset=0)
        rows = _rows(lambda o: (s.get_playlist(pid, limit=500, offset=o).get('tracks') or {}).get('items') or [], 500)
        return head.get('name'), [(t['id'], [((t.get('performer') or {}).get('id'), (t.get('performer') or {}).get('name'))])
                                  for t in rows]
    rows = _rows(lambda o: (s.get_playlist(pid, 500, o).get('SONGS') or {}).get('data') or [], 500)
    info = s.get_playlist(pid, 1, 0).get('DATA') or {}
    return info.get('TITLE'), [(t['SNG_ID'], [(a.get('ART_ID'), a.get('ART_NAME'))
                                              for a in t.get('ARTISTS') or [t]]) for t in rows]


ARTIST_LINKS = {'tidal': 'https://tidal.com/artist/{}', 'qobuz': 'https://open.qobuz.com/artist/{}',
                'deezer': 'https://www.deezer.com/artist/{}', 'spotify': 'https://open.spotify.com/artist/{}',
                'applemusic': 'https://music.apple.com/us/artist/{}'}


def _apple_artists(api, ids):
    """Who is on each of these songs; playlists do not say, the song catalogue does."""
    out = []
    for k in range(0, len(ids), 100):
        for song in api.get(f'/catalog/{api.storefront}/songs',
                            {'ids': ','.join(ids[k:k + 100]), 'include': 'artists'}).get('data') or []:
            out.append([(a.get('id'), (a.get('attributes') or {}).get('name')) for a in abq._apple_rel_artists(song)])
    return out


def artists_in(core, url):
    """The artists of a playlist, the most repeated first, each one once."""
    service, kind, mid = read_link(core, url)
    _, tracks = playlist(core, service, mid)
    credits = _apple_artists(abq._apple_api(core), [t for t, _ in tracks]) if service == 'applemusic' \
        else [who for _, who in tracks]
    found = {}
    for who in credits:
        for aid, name in dict(who).items():
            if aid and name:
                entry = found.setdefault(str(aid), {'url': ARTIST_LINKS[service].format(aid), 'name': name, 'count': 0})
                entry['count'] += 1
    return sorted(found.values(), key=lambda a: (-a['count'], a['name'].casefold()))


def artist(core, service, aid):
    """(name, album ids)."""
    if service == 'tidal':
        s = core.session(service)
        path = f'artists/{aid}/albums'
        albums = _tidal_items(s, path) + _tidal_items(s, path, filter='EPSANDSINGLES')
        return abq.artist_name_of(core, service, aid), [a['id'] for a in albums]
    if service == 'deezer':      # the module reads every album one by one: minutes for a big artist
        s, rows, offset = core.session(service), [], 0
        while True:
            page = s.get_artist_albums_public(aid, offset, 100)
            rows += page
            offset += len(page)
            if len(page) < 100:
                return s.get_artist_name(aid), [a['id'] for a in rows]
    info = core.module(service).get_artist_info(aid, False)
    return info.name, [a.get('id') if isinstance(a, dict) else getattr(a, 'id', a) for a in info.albums]


def download_url(service, kind, i):
    if service == 'spotify':                       # abq has no track_url for it: Spotify is never a source
        return f'https://open.spotify.com/{kind}/{i}'
    url = abq.track_url(service, i)
    return url if kind == 'track' else url.replace('/track/', '/album/').replace('/song/', '/album/')


def read_link(core, url):
    """(service, kind, id) of a watched link."""
    if 'music.apple.com' in url:                     # abq's parser does not know Apple links
        pid = abq._apple_playlist_id(url)
        service, kind, mid = 'applemusic', 'playlist' if pid else 'artist', pid or url.rstrip('/').split('/')[-1]
    else:
        service, kind, mid = abq.parse_media_url(url.replace('/interpreter/', '/artist/'))   # Qobuz's word for it
    if service == 'applemusic' and not abq._apple_api(core):
        raise RuntimeError('Apple Music: not signed in')
    return service, kind, mid


def look(core, url):
    service, kind, mid = read_link(core, url)
    if kind == 'playlist':
        name, tracks = playlist(core, service, mid)
        ids = [t for t, _ in tracks]
        item = 'track'
    else:
        name, ids = artist(core, service, mid)
        item = 'album'
    return name or '', {str(i): download_url(service, item, i) for i in ids if i}


def main():
    asked, out = json.load(sys.stdin), sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        core = abq.Core()
        if isinstance(asked, dict):                      # the artists of one playlist
            try:
                result = {'artists': artists_in(core, asked['artists'])}
            except (Exception, SystemExit) as e:
                result = {'error': str(e) or type(e).__name__}
            print(json.dumps(result), file=out, flush=True)
            return
        for url in asked:
            def attempt(url=url):
                try:
                    name, items = look(core, url)
                    return {'url': url, 'name': name, 'items': items}
                except (Exception, SystemExit) as e:
                    return {'url': url, 'error': str(e) or type(e).__name__}
            # one link that hangs must not stop the rest
            result = abq.call_timeout(attempt, LINK_TIMEOUT, default={'url': url, 'error': 'timeout'})
            print(json.dumps(result), file=out, flush=True)
            time.sleep(0.5)          # a steady pace: the services block bursts


if __name__ == '__main__':
    main()
