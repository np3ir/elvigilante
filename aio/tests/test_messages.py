"""What a download box shows is said in the language of the page."""
import pytest

from aio import messages

LYRICS = '[lyrics] saved 1 synced (.lrc) + 1 plain (.txt) in /lyrics; 0 already there; 2 with no lyrics anywhere'
SEEN = [
    'To download: 1 (quality upgrades: 1)   |   already in library: 2 (1 under another ISRC)   |   no FLAC source: 0',
    'Done.', 'Nothing to download.', LYRICS, '✔ MP3: 4 song(s) in the library', '✔ AAC: 1 song(s) in Para el carro',
    '✔ recovered 2 track(s) newly downloaded via cross-service fallback',
    '• 1 failed track(s) were already in the library (confirmed during fallback)',
    '⚠️ 3 track(s) could NOT be downloaded from the tried service(s) for THIS account (restricted / unavailable here; the FLAC may exist in the catalog or for another account):',
    '⚠️ 1 downloaded file(s) look wrong (kept, not deleted) -> listed in abq_pendientes.csv:',
    '• videos: 1 new, 0 already there, 0 failed',
    '• videos: skipped, TIDAL has no clear artist called "Adele"',
    'Unsupported link: https://tidal.com/x/1', 'Use an artist, album, playlist, mix or track URL.',
]


@pytest.mark.parametrize('line', SEEN)
def test_every_result_line_has_both_languages(line):
    assert messages.summary(line, 'es') != messages.summary(line, 'en') or line.startswith('http')
    assert messages.summary(line, 'es') != line


def test_lyrics_result():
    assert messages.summary(LYRICS, 'es') == 'Letras — guardadas: 2 · sin letra: 2'
    assert messages.summary(LYRICS, 'en') == 'Lyrics — saved: 2 · not found: 2'


def test_a_bilingual_message_shows_one_half():
    assert messages.summary('[1/1] a: en español / x\x1fin english', 'es') == '[1/1] a: en español / x'
    assert messages.summary('El video llegó vacío / The video arrived empty', 'en') == 'The video arrived empty'


@pytest.mark.parametrize('line, es, en', [
    ('Checked 3/10 recording(s) available on qobuz', 'Buscando: 3/10', 'Searching: 3/10'),
    ('Downloading audio...', 'Descargando…', 'Downloading…'),
    ('some internal line', 'Trabajando…', 'Working…'),
    ('', '', ''),
])
def test_progress(line, es, en):
    assert (messages.progress(line, 'es'), messages.progress(line, 'en')) == (es, en)


def test_tidal_sign_in():
    assert messages.summary('TIDAL: sign in first (orpheus <any TIDAL link>).', 'es') == 'TIDAL: primero conecta tu cuenta en Cuentas.'
    assert messages.summary('TIDAL: sign in first (orpheus <any TIDAL link>).', 'en') == 'TIDAL: connect your account in Accounts first.'
