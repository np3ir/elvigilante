import hashlib
import json
import re
from pathlib import Path

import pytest

from aio import i18n

PAGES = ['/', '/cuentas', '/apple', '/ajustes']
TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
H = {'Host': 'localhost:8765'}


@pytest.mark.parametrize('page', PAGES)
@pytest.mark.parametrize('lang', ['es', 'en'])
def test_every_page_renders_in_both_languages(client, page, lang):
    r = client.get(f'{page}?lang={lang}', headers=H)
    assert r.status_code == 200
    assert f'<html lang="{lang}"' in r.text


def test_accept_language_picks_spanish(client):
    r = client.get('/', headers={**H, 'Accept-Language': 'es-PR,es;q=0.9,en;q=0.8'})
    assert '<html lang="es"' in r.text


def test_accept_language_other_falls_back_to_english(client):
    r = client.get('/', headers={**H, 'Accept-Language': 'de-DE'})
    assert '<html lang="en"' in r.text


def test_home_without_accounts_points_to_setup(client):
    r = client.get('/?lang=es', headers=H)
    assert 'href="/cuentas?lang=es"' in r.text and i18n.TEXT['es']['setup_needed'] in r.text


def test_both_languages_have_the_same_keys():
    assert set(i18n.TEXT['es']) == set(i18n.TEXT['en'])
    assert all(v.strip() for lang in i18n.TEXT.values() for v in lang.values())


def test_templates_only_use_known_keys():
    used = set()
    for f in TEMPLATES.glob('*.html'):
        used |= set(re.findall(r"""t\(['"]([a-z0-9_]+)['"]\)""", f.read_text(encoding='utf-8')))
    assert used and used <= set(i18n.TEXT['es'])


@pytest.mark.parametrize('page', PAGES)
def test_spanish_pages_have_no_english_labels(client, page):
    text = re.sub(r'<[^>]+>', ' ', client.get(f'{page}?lang=es', headers=H).text)
    for word in ('Download', 'Accounts', 'Settings', 'Save', 'Sign in', 'Upload', 'Queue', 'Quality'):
        assert word not in text, (page, word)


def test_settings_api_saves_quality_and_services(client, dirs):
    data, _ = dirs
    (data / 'config' / 'settings.json').write_text(json.dumps(
        {'global': {'artist_best_quality': {'default_quality': 'best'}}}), encoding='utf-8')
    o = {**H, 'Origin': 'http://localhost:8765'}
    r = client.post('/api/settings', json={'quality': 'lossless', 'disabled_services': ['deezer', 'bogus']}, headers=o)
    assert r.status_code == 200
    s = json.loads((data / 'config' / 'settings.json').read_text(encoding='utf-8'))
    assert s['global']['artist_best_quality']['default_quality'] == 'lossless'
    assert s['global']['artist_best_quality']['disabled_services'] == ['deezer']
    assert client.get('/api/settings', headers=H).json() == {
        'quality': 'lossless', 'format': 'flac', 'disabled_services': ['deezer']}


def test_other_formats_go_to_the_library_unless_a_folder_is_chosen(client, dirs):
    data, _ = dirs
    (data / 'config' / 'settings.json').write_text('{"global": {}}', encoding='utf-8')
    o = {**H, 'Origin': 'http://localhost:8765'}

    def save(**more):
        return client.post('/api/settings', json={'quality': 'best', **more}, headers=o).status_code

    def saved():
        s = json.loads((data / 'config' / 'settings.json').read_text(encoding='utf-8'))
        return s['global']['artist_best_quality'].get('other_formats_folder', '')

    page = lambda: client.get('/ajustes?lang=es', headers=H).text
    assert 'value="library" checked' in page()
    assert save(formats_folder=' Para el carro/ ') == 200 and saved() == 'Para el carro'
    assert 'value="folder" checked' in page() and 'value="Para el carro"' in page()
    assert save() == 200 and saved() == 'Para el carro'                 # an older page says nothing about it
    for bad in ('../fuera', 'C:\\Musica', 'a//b', 'x' * 201):
        assert save(formats_folder=bad) == 400 and saved() == 'Para el carro', bad
    assert save(formats_folder='') == 200 and saved() == ''


def test_skipping_what_is_owned_is_a_box_in_settings(client, dirs):
    data, _ = dirs
    path = data / 'config' / 'settings.json'
    path.write_text('{"global": {}}', encoding='utf-8')
    o = {**H, 'Origin': 'http://localhost:8765'}
    ticked = lambda: bool(re.search(r'name="skip_owned" checked', client.get('/ajustes?lang=es', headers=H).text))
    for sent, expected in ((None, False), (True, True), (None, True), (False, False)):      # None: an older page
        assert client.post('/api/settings', json={'quality': 'best', 'skip_owned': sent}, headers=o).status_code == 200
        assert ticked() == expected, sent


def chosen_format(client, page):
    select = re.search(r'<select[^>]*name="format".*?</select>', client.get(page, headers=H).text, re.S).group(0)
    return re.findall(r'<option value="(\w+)" selected>', select)


def test_the_default_format_comes_already_chosen_at_home(client, dirs):
    data, _ = dirs
    path = data / 'config' / 'settings.json'
    path.write_text('{}', encoding='utf-8')
    o = {**H, 'Origin': 'http://localhost:8765'}
    assert chosen_format(client, '/') == chosen_format(client, '/ajustes') == ['flac']
    assert client.post('/api/settings', json={'quality': 'best', 'format': 'aac'}, headers=o).status_code == 200
    assert chosen_format(client, '/') == chosen_format(client, '/ajustes') == ['aac']
    # a page left open from before the update does not send it: what was chosen stays
    assert client.post('/api/settings', json={'quality': 'best'}, headers=o).status_code == 200
    assert client.get('/api/settings', headers=H).json()['format'] == 'aac'
    assert client.post('/api/settings', json={'quality': 'best', 'format': 'wma'}, headers=o).status_code == 400
    job = client.post('/api/jobs', json={'url': 'https://tidal.com/album/1'}, headers=o).json()['id']
    assert next(j for j in client.get('/api/jobs', headers=H).json()['jobs'] if j['id'] == job)['format'] == 'aac'


def test_settings_api_rejects_unknown_quality(client, dirs):
    data, _ = dirs
    (data / 'config' / 'settings.json').write_text('{}', encoding='utf-8')
    o = {**H, 'Origin': 'http://localhost:8765'}
    assert client.post('/api/settings', json={'quality': 'mp3'}, headers=o).status_code == 400


@pytest.mark.parametrize('page', PAGES)
def test_every_page_carries_the_warning(client, page):
    assert 'uso personal, educativo y de archivo' in client.get(f'{page}?lang=es', headers=H).text
    assert 'personal, educational, and archival purposes only' in client.get(f'{page}?lang=en', headers=H).text


def test_cancel_over_the_page(client):
    o = {**H, 'Origin': 'http://localhost:8765'}
    assert client.post('/api/jobs/nope/cancel', headers=o).status_code == 409


def test_every_page_says_the_version_that_is_running(client, monkeypatch):
    monkeypatch.setenv('AIO_VERSION', '9.8.7')
    for path in ('/', '/cuentas', '/apple', '/ajustes'):
        assert '9.8.7' in client.get(path, headers=H).text


def test_an_update_never_runs_the_script_the_browser_kept(client):
    """A new page with last version's app.js sent no format, so an MP3 came down as FLAC."""
    page = client.get('/?lang=es', headers=H).text
    for name in ('app.js', 'app.css'):
        body = client.get(f'/static/{name}', headers=H).content
        address = f'/static/{name}?v={hashlib.sha256(body).hexdigest()[:12]}'
        assert f'"{address}"' in page
        assert client.get(address, headers=H).content == body
