"""TIDAL videos. OrpheusDL's TIDAL module has no videos, so they are listed and downloaded here, for the
computer (`orpheus videos <link>`) and for the Android app (which carries this same file).

TIDAL gives a video as an HLS list of MPEG-TS pieces. Joined they are one .ts file,
turned into .mp4 without re-encoding: with ffmpeg here, with MediaMuxer on the phone."""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from urllib.parse import urljoin, urlparse

from utils.guests import _plain

QUALITY = 'video'  # takes the place of 'lossless' or 'hifi' in a request
BYTES_PER_SECOND = 700_000  # a 1080p video, roughly
KINDS = ('video', 'artist', 'playlist')
_PAGE = 100

# Where a video goes inside its folder: pieces in braces, a slash opens another folder. The same everywhere.
# The default names them as tiddl-elvigilante does, so a library made with it stays one.
DEFAULT_FORMAT = '{artist_initials}/{artist}/({release_year}) {artists} - {title}{explicit}'
FOLDERS = ('{artist_initials}/{artist}', '{artist}', '{release_year}/{artist}', '')
NAMES = ('({release_year}) {artists} - {title}{explicit}', '{artist} - {title}', '{title}', '{release_date} {artist} - {title}')
PIECES = ('artist', 'artists', 'artist_initials', 'title', 'release_year', 'release_date', 'explicit')
_PIECE = re.compile(r'\{(\w+)\}')


def place(chosen, row, clean, move_guests=True):
    """[folder, ..., file name without extension] for a video. `clean` makes one name safe on this system.
    Without `move_guests`, a guest not credited stays in the title, as tiddl-elvigilante leaves it."""
    from utils.guests import split_guests
    from utils.strings import dedup_artists, get_alpha_bucket, sanitize_filename

    credited = row.get('artists') or []
    main = sorted(dedup_artists([a.get('name') for a in credited if a.get('type') in ('MAIN', None) and a.get('name')]))
    featured = sorted(dedup_artists([a.get('name') for a in credited if a.get('type') == 'FEATURED' and a.get('name')], exclude=main))
    artist = artist_of(row) or (main[0] if main else 'Unknown')
    title, guests = split_guests(row.get('title') or '', main + featured)
    if not move_guests and guests:
        title, guests = row['title'].strip(), []
    title = title or str(row.get('id'))
    every = main + sorted(dedup_artists(featured + guests, exclude=main))
    if row.get('version'):
        title += f" ({row['version']})"
    date = str(row.get('releaseDate') or row.get('streamStartDate') or '')[:10]
    values = {'artist': artist, 'artists': ' / '.join(every[:3]) + (' & others' if len(every) > 3 else '') or artist,
              'artist_initials': get_alpha_bucket(artist), 'title': title,
              'release_year': date[:4], 'release_date': date, 'explicit': ' (explicit)' if row.get('explicit') else ''}

    def fill(part):
        # A piece the video does not have goes with its brackets and its separator.
        part = _PIECE.sub(lambda m: m[0] if values.get(m[1]) or m[1] == 'explicit' else '\0', part)
        part = re.sub(r'[(\[]\s*\0\s*[)\]]', '\0', part)
        part = re.sub(r'[\s._-]*\0[\s._-]*$', '', part)
        part = re.sub(r'\0[\s._-]*', '', part)
        return re.sub(r'\s+', ' ', _PIECE.sub(lambda m: values.get(m[1], ''), part)).strip().rstrip('. ')

    def safe(part, reserve=0):
        return clean(sanitize_filename(part, max_len=255, reserve_bytes=reserve))

    *folders, name = (chosen or DEFAULT_FORMAT).split('/')
    return [safe(f) for f in map(fill, folders) if f] + [safe(fill(name) or title, 24)]


def both(es, en):
    """A message for the owner. The app shows one half; bridge.both has the same format."""
    return f'{es}\x1f{en}'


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


# The computer

def parse(link):
    """(kind, id) of a TIDAL link that may hold videos, or None."""
    url = urlparse(link)
    if url.hostname not in ('tidal.com', 'www.tidal.com', 'listen.tidal.com'):
        return None
    parts = [p for p in url.path.split('/') if p]
    for kind, media_id in reversed(list(zip(parts, parts[1:]))):
        if kind in KINDS and re.fullmatch(r'[0-9a-fA-F-]{36}' if kind == 'playlist' else r'\d+', media_id):
            return kind, media_id
    return None


def same_artist(client, name):
    """The TIDAL id of the artist called `name`. Small namesakes are common ("Adele", "Bad Bunny"), so the
    one at least twice as popular as the next is it; None when there is none, or no clear one."""
    found = client._get('search/artists', {'query': name, 'limit': 50, 'countryCode': client.sessions['TV'].country_code})
    same = sorted((a for a in found.get('items') or [] if _plain(a.get('name') or '') == _plain(name)),
                  key=lambda a: a.get('popularity') or 0, reverse=True)
    if not same or len(same) > 1 and (same[0].get('popularity') or 0) <= 2 * (same[1].get('popularity') or 0):
        return None
    return str(same[0]['id'])


def of_artist(orpheus, service, artist_id, name=None):
    """The TIDAL videos that go with an artist link, when `artist_downloading.download_videos` is on.
    Never raises: the music is already downloaded."""
    if not orpheus.settings['global'].get('artist_downloading', {}).get('download_videos'):
        return
    try:
        if service != 'tidal':
            client = orpheus.load_module('tidal').session
            name = name or orpheus.load_module(service).get_artist_info(artist_id, False).name
            artist_id = same_artist(client, name)
            if not artist_id:
                print(f'• videos: skipped, TIDAL has no clear artist called "{name}"')
                return
            print(f'• videos: taking "{name}" as https://tidal.com/artist/{artist_id}')
        run(orpheus, [f'https://tidal.com/artist/{artist_id}'])
    except Exception as error:
        print(f'• videos: {_said(error)}')


def of_playlist(orpheus, service, playlist_id):
    """The videos inside a TIDAL playlist, with the same switch as the artist's ones. Never raises."""
    if not orpheus.settings['global'].get('artist_downloading', {}).get('download_videos'):
        return
    if service != 'tidal':
        print('• videos: only TIDAL playlists have them')
        return
    try:
        run(orpheus, [f'https://tidal.com/playlist/{playlist_id}'])
    except Exception as error:
        print(f'• videos: {_said(error)}')


def run(orpheus, links, out=None):
    """`orpheus videos <links>`. Into `out`, else the videos folder of the settings, else <download folder>/Videos.
    Returns how many failed."""
    from utils.utils import sanitise_name

    settings = orpheus.settings['global']
    general = settings.get('general', {})
    out = out or general.get('video_download_path') or os.path.join(general.get('download_path') or 'downloads', 'Videos')
    chosen = settings.get('formatting', {}).get('video_format')
    module = orpheus.load_module('tidal')
    client = module.session
    if 'TV' not in client.sessions or getattr(module, '_is_guest_only', lambda: False)():
        print('TIDAL: sign in first (orpheus <any TIDAL link>).')
        return 1
    ffmpeg = shutil.which(settings.get('codec_conversion', {}).get('ffmpeg_path') or 'ffmpeg')
    failed = new = had = 0
    for link in links:
        found = parse(link)
        try:
            if not found:
                raise ValueError(none_here())
            title, _, rows = listed(client, *found)
        except Exception as error:
            print(f'{link}: {_said(error)}')
            failed += 1
            continue
        print(f'{title}: {len(rows)} video(s) -> {out}')
        for n, row in enumerate(rows, 1):
            stem = os.path.join(out, *place(chosen, row, sanitise_name))
            label = f'[{n}/{len(rows)}] {artist_of(row)} - {title_of(row)}'
            # also under the name tiddl-elvigilante gave it
            old = os.path.join(out, *place(chosen, row, sanitise_name, move_guests=False))
            if any(os.path.exists(path + end) for path in (stem, old) for end in ('.mp4', '.ts')):
                print(f'{label}: already there')
                had += 1
                continue
            try:
                _save(client, str(row['id']), stem, ffmpeg)
                print(f'{label}: done')
                new += 1
            except Exception as error:
                print(f'{label}: {_said(error)}')
                failed += 1
    print(f'• videos: {new} new, {had} already there, {failed} failed' if new or had or failed
          else '• videos: none in this link')
    return failed


def _save(client, video_id, stem, ffmpeg):
    """Built apart and moved when whole, so a cut download is never taken as done."""
    with tempfile.TemporaryDirectory() as temp:
        pieces, whole = os.path.join(temp, 'video.ts'), os.path.join(temp, 'video.mp4')
        download(client, video_id, pieces, lambda: None)
        wrapped = ffmpeg and subprocess.run(
            [ffmpeg, '-y', '-loglevel', 'error', '-i', pieces, '-c', 'copy', '-movflags', '+faststart', whole],
            stdin=subprocess.DEVNULL, capture_output=True).returncode == 0
        source, target = (whole, stem + '.mp4') if wrapped else (pieces, stem + '.ts')
        os.makedirs(os.path.dirname(target), exist_ok=True)
        part = f'{target}.{os.getpid()}.part'      # several downloads may run at once
        shutil.move(source, part)
        os.replace(part, target)


def _said(error):
    """Without what follows a question mark: the addresses are signed."""
    return re.sub(r'\?\S+', '?…', str(error)).replace('\x1f', ' / ') or type(error).__name__
