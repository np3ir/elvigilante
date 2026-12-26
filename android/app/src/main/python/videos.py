"""TIDAL videos. OrpheusDL has no videos, so they are listed and downloaded here.

TIDAL gives a video as an HLS list of MPEG-TS pieces. Joined they are one .ts file,
which the phone turns into .mp4 without re-encoding (Remux.kt)."""
import base64
import json
import os
import re
from urllib.parse import urljoin

from bridge import both

QUALITY = 'video'  # takes the place of 'lossless' or 'hifi' in a request
BYTES_PER_SECOND = 700_000  # a 1080p video, roughly
KINDS = ('video', 'artist', 'playlist')
_PAGE = 100


def none_here():
    return both('En este enlace no hay videos: sirven los de un video, un artista o una playlist de TIDAL',
                'There are no videos in this link: use a TIDAL video, artist or playlist')


def listed(client, kind, media_id):
    """(title, artist, rows) of a video, or of the videos of an artist or a playlist."""
    if kind == 'video':
        row = client.get_video(media_id)
        return title_of(row), artist_of(row), [row]
    if kind == 'artist':
        name = client.get_artist(media_id)['name']
        return name, '', _pages(lambda offset: client._get(f'artists/{media_id}/videos', {'limit': _PAGE, 'offset': offset}))
    title = client.get_playlist(media_id)['title']
    items = _pages(lambda offset: client._get(f'playlists/{media_id}/items', {'limit': _PAGE, 'offset': offset}))
    return title, '', [one['item'] for one in items if one.get('type') == 'video']


def _pages(page):
    rows = []
    while True:
        answer = page(len(rows))
        rows += answer.get('items') or []
        if not answer.get('items') or len(rows) >= answer.get('totalNumberOfItems', 0):
            return rows


def title_of(row):
    title = (row.get('title') or '').strip()
    return title + (f" ({row['version']})" if row.get('version') else '')


def artist_of(row):
    main = row.get('artist') or next(iter(row.get('artists') or []), None) or {}
    return main.get('name') or ''


def download(client, video_id, path, check):
    """Into `path`, as MPEG-TS, the best TIDAL gives. `check` raises when the owner stops."""
    import requests
    answer = client._get(f'videos/{video_id}/playbackinfopostpaywall',
                         {'videoquality': 'HIGH', 'playbackmode': 'STREAM', 'assetpresentation': 'FULL'},
                         session_override=client.sessions['TV'])
    if answer.get('assetPresentation', 'FULL') != 'FULL':
        raise RuntimeError(both('TIDAL solo dio una muestra de este video', 'TIDAL gave only a preview of this video'))
    manifest = json.loads(base64.b64decode(answer['manifest']))

    def text(url):
        with requests.get(url, timeout=30) as got:
            got.raise_for_status()
            return got.text

    url = manifest['urls'][0]
    lines = text(url).splitlines()
    best = _best(lines)
    if best:
        url = urljoin(url, best)
        lines = text(url).splitlines()
    if any(line.startswith('#EXT-X-KEY') and 'METHOD=NONE' not in line for line in lines):
        raise RuntimeError(both('TIDAL entregó este video cifrado', 'TIDAL delivered this video encrypted'))
    pieces = [urljoin(url, line.strip()) for line in lines if line.strip() and not line.startswith('#')]
    if not pieces:
        raise RuntimeError(both('TIDAL no dio el video', 'TIDAL did not give the video'))
    with open(path, 'wb') as file:
        for piece in pieces:
            check()
            with requests.get(piece, timeout=60, stream=True) as got:
                got.raise_for_status()
                for chunk in got.iter_content(1 << 16):
                    file.write(chunk)
    if not os.path.getsize(path):
        raise RuntimeError(both('El video llegó vacío', 'The video arrived empty'))


def _best(lines):
    """The address of the largest picture in a list of qualities, or None when this already is the list of pieces."""
    found = []
    for n, line in enumerate(lines):
        if line.startswith('#EXT-X-STREAM-INF'):
            size = re.search(r'RESOLUTION=(\d+)x(\d+)', line)
            rate = re.search(r'[:,]BANDWIDTH=(\d+)', line)
            address = next((other.strip() for other in lines[n + 1:] if other.strip() and not other.startswith('#')), None)
            if address:
                found.append((int(size[1]) * int(size[2]) if size else 0, int(rate[1]) if rate else 0, address))
    return max(found)[2] if found else None
