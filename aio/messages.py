"""The download boxes show what abq and orpheus print (English): said here in the language of the page."""
import re

_VIDEO_ERRORS = [   # utils/tidal_videos.both(): jobs may carry "es / en"
    ('En este enlace no hay videos: sirven los de un video, un artista o una playlist de TIDAL',
     'There are no videos in this link: use a TIDAL video, artist or playlist'),
    ('TIDAL solo dio una muestra de este video', 'TIDAL gave only a preview of this video'),
    ('TIDAL entregó este video cifrado', 'TIDAL delivered this video encrypted'),
    ('TIDAL no dio el video', 'TIDAL did not give the video'),
    ('El video llegó vacío', 'The video arrived empty'),
]

# (pattern, Spanish, English); English None = the line is fine as it is
_RULES = [
    (r'quality upgrades: (\d+)', r'mejoras de calidad: \1', None),
    (r'To download: ', 'Por bajar: ', None),
    (r'already in library: ', 'ya las tenías: ', None),
    (r'\((\d+) under another ISRC\)', r'(\1 con otro ISRC)', None),
    (r'no FLAC source: ', 'sin FLAC: ', None),
    (r'^Done\.$', 'Listo.', None),
    (r'^⚠️ Dolby Atmos: only TIDAL links$', '⚠️ Dolby Atmos: solo con enlaces de TIDAL', None),
    (r'^✔ without FLAC: (\d+) song\(s\) delivered$', r'✔ sin FLAC: \1 canción(es) entregadas', None),
    (r'^✔ (MP3|AAC|Atmos): (\d+) song\(s\) in the library$', r'✔ \1: \2 canción(es) en tu biblioteca', None),
    (r'^✔ (MP3|AAC|Atmos): (\d+) song\(s\) in (.*)$', r'✔ \1: \2 canción(es) en \3', None),
    (r'^Nothing to download\.$', 'Nada que bajar.', None),
    (r'recovered (\d+) track\(s\) newly downloaded via cross-service fallback',
     r'\1 canción(es) recuperadas desde otro servicio', None),
    (r'(\d+) failed track\(s\) were already in the library \(confirmed during fallback\)',
     r'\1 canción(es) que fallaron ya estaban en tu biblioteca', None),
    (r'(\d+) track\(s\) could NOT be downloaded from the tried service\(s\).*',
     r'\1 canción(es) NO se pudieron bajar con esta cuenta (restringidas o no disponibles)', None),
    (r'(\d+) downloaded file\(s\) look wrong \(kept, not deleted\).*',
     r'\1 archivo(s) descargados parecen mal (se conservan); anotados en abq_pendientes.csv', None),
    (r'videos: (\d+) new, (\d+) already there, (\d+) failed',
     r'videos: \1 nuevos, \2 ya las tenías, \3 con error', None),
    (r'^• videos: none in this link$', 'Videos: este enlace no tiene', 'Videos: none in this link'),
    (r'^• videos: only TIDAL playlists have them$', 'Videos: solo las playlists de TIDAL los traen', 'Videos: only TIDAL playlists have them'),
    (r'videos: skipped, TIDAL has no clear artist called (.*)',
     r'videos: omitidos, TIDAL no tiene un artista claro llamado \1', None),
    (r': done$', ': listo', None),
    (r': already there$', ': ya lo tenías', None),
    (r'^Unsupported link: ', 'Enlace no admitido: ', None),
    (r'^Use an artist, album, playlist, mix or track URL\.', 'Usa un enlace de artista, álbum, playlist, mix o canción.', None),
    (r'^Mixes only exist on Tidal\.', 'Los mixes solo existen en TIDAL.', None),
    (r'^Unrecognised service in URL netloc: ', 'Servicio no reconocido en el enlace: ', None),
    (r'^Could not extract an? (\w+) id from: ', r'No se pudo leer el identificador (\1) de: ', None),
    (r'^TIDAL: sign in first .*', 'TIDAL: primero conecta tu cuenta en Cuentas.', 'TIDAL: connect your account in Accounts first.'),
    (r'^could not start abq: ', 'no se pudo iniciar la descarga: ', None),
]
_LYRICS = re.compile(r'\[lyrics\] saved (\d+) synced \(\.lrc\) \+ (\d+) plain \(\.txt\) in .*; '
                     r'(\d+) already there; (\d+) with no lyrics anywhere')


def _lyrics(found, es):
    lrc, txt, had, none = map(int, found.groups())
    names = ('guardadas', 'ya las tenías', 'sin letra') if es else ('saved', 'already saved', 'not found')
    parts = ' · '.join(f'{name}: {n}' for name, n in zip(names, (lrc + txt, had, none)) if n)
    return f'{"Letras" if es else "Lyrics"} — {parts or ("nada nuevo" if es else "nothing new")}'


def _line(line, es):
    line = _LYRICS.sub(lambda m: _lyrics(m, es), line)
    for spanish, english in _VIDEO_ERRORS:
        for sep in ('\x1f', ' / '):
            line = line.replace(spanish + sep + english, spanish if es else english)
    if '\x1f' in line:
        line = line.split('\x1f')[0 if es else 1]
    for pattern, spanish, english in _RULES:
        if es:
            line = re.sub(pattern, spanish, line)
        elif english:
            line = re.sub(pattern, english, line)
    return line


def summary(text, lang):
    return '\n'.join(_line(line, lang == 'es') for line in (text or '').split('\n'))


def progress(line, lang):
    """The last line of a running download: anything not known reads as just "working"."""
    es = lang == 'es'
    if not line:
        return ''
    track = re.match(r'Track (\d+)/(\d+)$', line)
    if track:
        return f'Canción {track[1]} de {track[2]}' if es else f'Song {track[1]} of {track[2]}'
    checked = re.match(r'(?:Checked|probed) (\d+/\d+) ', line)
    if checked:
        return f'{"Buscando" if es else "Searching"}: {checked[1]}'
    if re.match(r'(\[\d+/\d+\]|\[lyrics\]|To download:|•|✔|⚠)', line):
        return _line(line, es)
    if line.startswith('Downloading'):
        return 'Descargando…' if es else 'Downloading…'
    return 'Trabajando…' if es else 'Working…'
