"""A song by a guest is filed with the artist of its album, also when it is downloaded on its own (what abq and the app do)."""
from types import SimpleNamespace

import pytest

import modules.deezer.interface as deezer
import modules.qobuz.interface as qobuz
from orpheus.music_downloader import _folder_artist
from utils.models import CodecOptions, ImageFileTypeEnum, QualityEnum

TRACK = {'SNG_ID': '12', 'SNG_TITLE': 'bajo candau', 'ART_NAME': 'Gyanma', 'ART_ID': '2', 'ARTISTS': [{'ART_NAME': 'Gyanma'}, {'ART_NAME': 'RaiNao'}],
         'ALB_ID': '7', 'ALB_TITLE': 'CAPICU', 'ALB_PICTURE': 'x', 'ISRC': 'I', 'TRACK_NUMBER': '12', 'DISK_NUMBER': '1',
         'AVAILABLE_COUNTRIES': {'STREAM_ADS': ['US']}, 'FILESIZE_FLAC': '9', 'TRACK_TOKEN': 't', 'TRACK_TOKEN_EXPIRE': 0}


def deezer_song(monkeypatch, album, **kwargs):
    monkeypatch.setattr(deezer, 'flac_only', lambda: True)
    module = object.__new__(deezer.ModuleInterface)
    module._ensure_credentials = lambda: None
    module.quality_parse = {QualityEnum.LOSSLESS: 'FLAC'}
    module.default_cover = SimpleNamespace(resolution=100, compression='high', file_type=ImageFileTypeEnum.jpg)
    module.compression_nums = {'high': 80}
    module.get_image_url = lambda *a: ''

    def get_album(album_id):
        assert album_id == '7'
        if isinstance(album, Exception):
            raise album
        return {'DATA': album}
    module.session = SimpleNamespace(is_authenticated=lambda: True, get_track=lambda i: {'DATA': dict(TRACK)}, get_album=get_album,
                                     country='US', available_formats=['FLAC'], get_track_public=lambda i: None)
    return module.get_track_info('12', QualityEnum.LOSSLESS, CodecOptions(False, False), **kwargs)


@pytest.mark.parametrize('album_artist', ['RaiNao', 'Various Artists'])
def test_deezer_song_on_its_own_keeps_the_album_artist(monkeypatch, album_artist):
    info = deezer_song(monkeypatch, {'ART_NAME': album_artist, 'LABEL_NAME': 'L', 'UPC': '1'})
    assert info.tags.album_artist == album_artist
    assert info.artists == ['Gyanma', 'RaiNao']


def test_deezer_album_page_that_fails_leaves_the_song_artist(monkeypatch):
    assert deezer_song(monkeypatch, OSError('x')).tags.album_artist == 'Gyanma'


def test_deezer_song_of_a_whole_album_does_not_ask_again(monkeypatch):
    tags = {'album_artist': 'RaiNao', 'label': 'L', 'upc': '1', 'genres': ['Pop']}
    assert deezer_song(monkeypatch, AssertionError(), alb_tags=tags).tags.album_artist == 'RaiNao'


def test_qobuz_album_that_opens_with_a_guest():
    """The names of the first song follow the artist of the album; they never go before."""
    first = {'performer': {'name': 'Gyanma'}, 'performers': 'Gyanma, MainArtist - RaiNao, FeaturedArtist'}
    names = qobuz._qobuz_album_artist_names(first, {'artist': {'name': 'RaiNao'}})
    assert names == ['RaiNao', 'Gyanma']
    assert _folder_artist(names) == 'RaiNao'
