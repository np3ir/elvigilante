"""`orpheus videos`: which links, where they are saved, and that nothing is repeated. No network."""
from types import SimpleNamespace

from utils import tidal_videos


def test_links():
    assert tidal_videos.parse('https://tidal.com/artist/33005') == ('artist', '33005')
    assert tidal_videos.parse('https://tidal.com/browse/video/1?u') == ('video', '1')
    assert tidal_videos.parse('https://tidal.com/album/5') is None
    assert tidal_videos.parse('https://open.qobuz.com/artist/1') is None


def test_an_artist_is_saved_once_per_artist_folder(tmp_path, monkeypatch, capsys):
    rows = [{'id': 1, 'title': 'A/B', 'artist': {'name': 'Ola'}}, {'id': 2, 'title': 'C', 'artist': {'name': 'Ola'}}]
    client = SimpleNamespace(sessions={'TV': None}, get_artist=lambda i: {'name': 'Ola'},
                             _get=lambda url, params: {'items': rows, 'totalNumberOfItems': 2})
    orpheus = SimpleNamespace(settings={'global': {'general': {'download_path': str(tmp_path)},
                                                'codec_conversion': {'ffmpeg_path': 'no-such-ffmpeg'}}},
                              load_module=lambda name: SimpleNamespace(session=client))
    got = []

    def fake(client, video_id, path, check):
        got.append(video_id)
        if video_id == '2' and got.count('2') == 1:
            raise RuntimeError('https://cdn/x?token=SECRET')
        open(path, 'wb').write(b'TS')

    monkeypatch.setattr(tidal_videos, 'download', fake)
    assert tidal_videos.run(orpheus, ['https://tidal.com/artist/3']) == 1
    assert 'SECRET' not in capsys.readouterr().out
    assert tidal_videos.run(orpheus, ['https://tidal.com/artist/3']) == 0
    assert got == ['1', '2', '2']
    saved = sorted(p.name for p in (tmp_path / 'Videos' / 'O' / 'Ola').iterdir())
    assert len(saved) == 2 and all(n.endswith('.ts') for n in saved)


def test_the_chosen_format():
    row = {'id': 7, 'title': 'For Us', 'artist': {'name': 'Ñu'}, 'artists': [{'name': 'Ñu'}, {'name': 'B'}],
           'releaseDate': '2001-05-04T00:00:00.000+0000', 'explicit': True}
    fmt = '{artist_initials}/{artist}/({release_year}) {artists} - {title}{explicit}'
    assert tidal_videos.place(None, row, str) == tidal_videos.place(fmt, row, str) == ['N', 'Ñu', '(2001) B ／ Ñu - For Us (explicit)']
    assert tidal_videos.place('{release_year}/({release_year}) {title}', {'id': 7, 'title': 'T'}, str) == ['T']


def test_named_as_tiddl_names_them():
    artists = [{'name': n, 'type': t} for n, t in (('Farruko', 'MAIN'), ('DJ Luian', 'MAIN'), ('Bad Bunny', 'MAIN'),
                                                   ('Zion', 'FEATURED'))]
    row = {'id': 1, 'title': 'Why? (feat. Zion) (feat. Bad Bunny)', 'version': 'Live', 'artist': {'name': 'Bad Bunny'}, 'artists': artists,
           'releaseDate': '2017-01-02'}
    assert tidal_videos.place(None, row, str) == [
        'B', 'Bad Bunny', '(2017) Bad Bunny ／ DJ Luian ／ Farruko & others - Why？ (Live)']


def test_guests_named_in_the_title_go_to_the_artists():
    def named(title, *artists):
        row = {'id': 1, 'title': title, 'artist': {'name': 'A'}, 'releaseDate': '2020',
               'artists': [{'name': n, 'type': 'MAIN'} for n in ('A', *artists)]}
        return tidal_videos.place('{artists} - {title}', row, str)[0]

    assert named('Song (feat. B)') == named('Song ft. B') == named('Song - Featuring B') == named('Song [Ft B]') == 'A ／ B - Song'
    assert named('Song (feat. B & C) (Live)') == 'A ／ B ／ C - Song (Live)'
    assert named('Song (con B)', 'B') == 'A ／ B - Song'
    assert named('Song (Con Banda)') == 'A - Song (Con Banda)'
    assert named('6 Ft. 7 Ft.') == 'A - 6 Ft. 7 Ft'
    row = {'id': 1, 'title': 'Song (feat. B)', 'artist': {'name': 'A'}, 'artists': [{'name': 'A', 'type': 'MAIN'}]}
    assert tidal_videos.place('{artists} - {title}', row, str, move_guests=False) == ['A - Song (feat. B)']


def test_an_artist_link_brings_videos_only_when_asked_and_only_for_a_sure_artist(monkeypatch, capsys):
    found = {'items': [{'id': 5, 'name': 'Adela', 'popularity': 40}, {'id': 6, 'name': 'ADÉLA', 'popularity': 30},
                       {'id': 8, 'name': 'Ola', 'popularity': 10}, {'id': 7, 'name': 'Ola', 'popularity': 90}]}
    client = SimpleNamespace(sessions={'TV': SimpleNamespace(country_code='US')}, _get=lambda url, params: found)
    settings = {'global': {'artist_downloading': {}}}
    orpheus = SimpleNamespace(settings=settings, load_module=lambda name: SimpleNamespace(session=client))
    got = []
    monkeypatch.setattr(tidal_videos, 'run', lambda o, links: got.extend(links))
    tidal_videos.of_artist(orpheus, 'tidal', '9')
    assert got == []
    settings['global']['artist_downloading']['download_videos'] = True
    tidal_videos.of_artist(orpheus, 'tidal', '9')
    tidal_videos.of_artist(orpheus, 'qobuz', '1', 'Ola')
    tidal_videos.of_artist(orpheus, 'qobuz', '1', 'Adela')
    assert got == ['https://tidal.com/artist/9', 'https://tidal.com/artist/7']
    assert 'no clear artist' in capsys.readouterr().out
