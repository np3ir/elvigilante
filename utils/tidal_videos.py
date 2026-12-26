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
_GUEST_WORDS = (r"f(?:ea)?t(?:\.|uring)?|with|w/|starring|guest(?: vocals:?)?|vocals?(?::| by)|prod(?:\.|uced by)|"
                r"(?:remix|edit|mix) by|vs\.?|x|×|pres(?:en)?t(?:s|a|e)?|collab(?:oration)?|con|junto a|y|"
                r"col(?:\.|aboraci[oó]n)?|invitado|voz(?: de)?|producido por|remix de|mit|avec|et")
_GUESTS = re.compile(r"(?:\s*[\(\[\{]\s*(?:" + _GUEST_WORDS + r")\s+([^)\}\]]+?)\s*[\)\]\}])"
                     r"|(?:\s+[-\u2013]\s+\s*(?:" + _GUEST_WORDS + r")\s+(.*))"
                     r"|(?:\s+f(?:ea)?t(?:\.|uring)?\s+(.*))", re.IGNORECASE)


def _plain(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.strip().lower()) if not unicodedata.combining(c))


# "feat." says for sure that a name follows; "con" or "with" may be part of the title, so their names are only
# removed when the video already credits them.
_SURE = re.compile(r'[\s\(\[\{\-\u2013]*f(?:ea)?t(?:\.|uring)?\s', re.IGNORECASE)


def _split_guests(title, artists):
    """('Song', ['B']) for 'Song (feat. B)': artists are named among the artists, never in the title.
    B is not repeated when already credited."""
    known = [_plain(a) for a in artists]
    found = []

    def credited(name):
        return name in known or any(re.search(rf'\b{re.escape(name)}\b', k) for k in known)

    def drop(match):
        guests = next((g for g in match.groups() if g), '')
        if credited(_plain(guests)):  # 'Tyler, The Creator' is one name
            return ''
        # '6 Ft. 7 Ft.' is a title, not a guest
        sure = _SURE.match(match[0]) and not title[:match.start()].rstrip()[-1:].isdigit()
        parts = [p.strip() for p in re.split(r'\s*(?:,|&|\+| and | y | et | und | con | with )\s*', guests, flags=re.IGNORECASE)]
        new = [p for p in parts if p and not credited(_plain(p))]
        if sure:
            found.extend(new)
            return ''
        if not new:
            return ''
        return match[0] if len(new) == len(parts) else match[0].replace(guests, ', '.join(new))

    return _GUESTS.sub(drop, title).strip(), found


def place(chosen, row, clean, move_guests=True):
    """[folder, ..., file name without extension] for a video. `clean` makes one name safe on this system.
    Without `move_guests`, a guest not credited stays in the title, as tiddl-elvigilante leaves it."""
    from utils.strings import dedup_artists, get_alpha_bucket, sanitize_filename

    credited = row.get('artists') or []
    main = sorted(dedup_artists([a.get('name') for a in credited if a.get('type') in ('MAIN', None) and a.get('name')]))
    featured = sorted(dedup_artists([a.get('name') for a in credited if a.get('type') == 'FEATURED' and a.get('name')], exclude=main))
    artist = artist_of(row) or (main[0] if main else 'Unknown')
    title, guests = _split_guests(row.get('title') or '', main + featured)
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
    failed = 0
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
                continue
            try:
                _save(client, str(row['id']), stem, ffmpeg)
                print(f'{label}: done')
            except Exception as error:
                print(f'{label}: {_said(error)}')
                failed += 1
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
        shutil.move(source, target + '.part')
        os.replace(target + '.part', target)


def _said(error):
    """Without what follows a question mark: the addresses are signed."""
    return re.sub(r'\?\S+', '?…', str(error)).replace('\x1f', ' / ') or type(error).__name__
