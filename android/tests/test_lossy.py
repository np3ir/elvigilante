"""MP3 and AAC, and the songs no service has in FLAC. The MP3 converter is the real one (native/build_lossy.sh pc);
Android's AAC encoder only exists on a phone: here a small AAC file stands in for what it makes."""
import os

import pytest

from conftest import run
from test_from_spotify import SERVICES
from test_worker import WORLD

if not os.path.exists(os.environ['LOSSY']):
    pytest.skip('run native/build_lossy.sh pc first', allow_module_level=True)

FORMATS = WORLD + '''
import lossy
from mutagen.id3 import ID3
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.flac import Picture
KEEP = Path(HOME) / 'kept'; KEEP.mkdir()
COVER = b'\\x89PNG cover'
def tagged(path, **more):
    f = FLAC(path); f.clear_pictures()
    for k, v in {'title': 'Canción', 'artist': ['Uno', 'AC/DC'], 'albumartist': 'Uno', 'album': 'Álbum', 'date': '2021', 'tracknumber': '03',
                 'totaltracks': '12', 'discnumber': '1', 'totaldiscs': '1', 'isrc': 'ESA012239568', 'bpm': '127.5', 'key': 'Am',
                 'label': 'Sello', 'lyrics': 'la la', 'comment': 'QOBUZ', **more}.items(): f[k] = v
    p = Picture(); p.type, p.mime, p.data = 3, 'image/png', COVER; f.add_picture(p); f.save()
def encoder(wav, m4a):
    import wave
    with wave.open(wav) as w: encoder.got = [w.getframerate(), w.getsampwidth(), w.getnchannels()]
    shutil.copy(FIXTURES / 'encoded.m4a', m4a); return ''
class Keeping(Phone):
    """Remembers what each file was."""
    toAac = staticmethod(encoder)
    def publish(self, path, folder, name):
        uri = Phone.publish(self, path, folder, name); shutil.copy(path, KEEP / (uri + os.path.splitext(name)[1])); return uri
phone = Keeping()
def places(): return sorted([f[0], f[1]] for f in phone.files.values())
'''
HOME = 'Music/OrpheusDL/'


def world(tmp_path, code):
    return run(tmp_path, FORMATS + code)


def both_services(tmp_path, code):
    return run(tmp_path, FORMATS + SERVICES + "phone = Keeping()\n" + code)


def test_mp3_carries_every_tag_where_players_look(tmp_path):
    got = world(tmp_path, '''
flac = os.path.join(HOME, 'x.flac'); shutil.copy(FIXTURES / 'tone.flac', flac); tagged(flac); before = open(flac, 'rb').read()
made = lossy.convert(flac, 'mp3', None); t = ID3(made, translate=False); info = MP3(made).info
show([round(info.bitrate, -3), info.sample_rate, abs(info.length - FLAC(flac).info.length) < 0.01, list(t.version), t['TPE1'].text, t['TIT2'].text,
      t['TSRC'].text, t['TBPM'].text, t['TKEY'].text, t['TRCK'].text, t['TALB'].text, t['TPE2'].text, t['TXXX:LABEL'].text,
      t.getall('USLT')[0].text, t.getall('COMM')[0].text, t.getall('APIC')[0].data == COVER, str(ID3(made)['TDRC']), open(flac, 'rb').read() == before,
      sorted(os.listdir(HOME))])
''')
    assert got[:4] == [320000, 44100, True, [2, 3, 0]]
    assert got[4:13] == [['Uno; AC/DC'], ['Canción'], ['ESA012239568'], ['127.5'], ['Am'], ['03/12'], ['Álbum'], ['Uno'], ['Sello']]
    assert got[13:18] == ['la la', ['QOBUZ'], True, '2021', True]
    assert not [name for name in got[18] if name.endswith('.wav')]


def test_aac_carries_every_tag_and_the_encoder_gets_cd_sound(tmp_path):
    got = world(tmp_path, '''
flac = os.path.join(HOME, 'x.flac'); shutil.copy(FIXTURES / 'tone.flac', flac); tagged(flac)
t = MP4(lossy.convert(flac, 'aac', encoder)).tags; own = lambda n: bytes(t['----:com.apple.iTunes:' + n][0]).decode()
show([encoder.got[:2], t['\\xa9ART'], own('ISRC'), own('BPM'), own('KEY'), own('initialkey'), t['trkn'], bytes(t['covr'][0]) == COVER,
      [int(n, 16) for n in own('iTunSMPB').split()[1:4:2]]])
''')
    assert got == [[44100, 2], ['Uno', 'AC/DC'], 'ESA012239568', '127.5', 'Am', 'Am', [[3, 12]], True, [2048, 44100]]


def test_an_aac_without_its_last_moments_is_not_accepted(tmp_path):
    assert world(tmp_path, '''
flac = os.path.join(HOME, 'x.flac'); shutil.copy(FIXTURES / 'tone.flac', flac)
try: lossy.convert(flac, 'aac', lambda wav, m4a: shutil.copy(FIXTURES / 'tone.m4a', m4a) and ''); show('accepted')
except RuntimeError as e: show([os.path.exists(flac), os.listdir(HOME).count('x.m4a')])
''') == [True, 0]


def test_an_encoder_that_fails_says_so_and_leaves_nothing(tmp_path):
    got = world(tmp_path, '''
phone.toAac = lambda wav, m4a: 'CodecException'
r = ask(ids=['1'], kind='track', quality='aac'); show([go(), brief(r), store.failures(r)[0]['reason'], phone.files, os.listdir(bridge.downloads())])
''')
    assert got[:2] == ['empty', ['failed', 0, 1]] and 'CodecException' in got[2]
    assert got[3] == {} and not [name for name in got[4] if name.startswith('1.')]


@pytest.mark.parametrize('quality, extension', [('mp3', '.mp3'), ('aac', '.m4a')])
def test_an_album_goes_with_the_music_and_never_counts_as_the_flac(tmp_path, quality, extension):
    got = world(tmp_path, f'''
r = ask(quality={quality!r}); a = [go(), brief(r), places()]
requested.clear(); again = ask(quality={quality!r}); go(); a += [requested[:], brief(again)]
flac = ask(); go(); show(a + [len(requested), brief(flac), len(phone.files), phone.deleted, places()])
''')
    home = HOME + 'Miles Davis/Kind of Blue'
    assert got[:3] == ['empty', ['done', 3, 0], [[home, f'{i}{extension}'] for i in (1, 2, 3)]]
    assert got[3:5] == [[], ['done', 3, 0]]                 # the same link again asks for nothing
    assert got[5:9] == [3, ['done', 3, 0], 6, []]           # the FLAC still comes, and both stay
    assert got[9] == sorted([home, f'{i}{end}'] for i in (1, 2, 3) for end in ('.flac', extension))


def test_the_flac_in_music_does_not_stop_the_mp3(tmp_path):
    got = world(tmp_path, "ask(); go(); requested.clear(); r = ask(quality='mp3'); go(); show([len(requested), brief(r), len(phone.files)])")
    assert got == [3, ['done', 3, 0], 6]


def test_mp3_goes_on_where_it_was(tmp_path):
    got = world(tmp_path, '''
phone.stop_after = 1; r = ask(quality='mp3'); first = go(); phone.stop_after = None; requested.clear(); show([first, go(), requested, brief(r)])
''')
    assert got == ['stopped', 'empty', ['2', '3'], ['done', 3, 0]]


def test_a_playlist_in_mp3_keeps_its_order(tmp_path):
    got = both_services(tmp_path, "r = add(quality='mp3'); go(); show([brief(r), places()])")
    home = HOME + 'Playlists/Mix'
    assert got == [['done', 3, 0], [[home, '001 - X - Song 3.mp3'], [home, '002 - X - Song 1.mp3'], [home, '003 - X - Song 2.mp3']]]


# Songs no service has in FLAC: 9 is only in TIDAL, in AAC.
LACKING = '''
def lossy_song(self, i):
    if i != '9': return get_song(self, i)
    p = os.path.join(bridge.downloads(), '9.m4a'); shutil.copy(FIXTURES / 'tone.m4a', p)
    f = MP4(p); f['\\xa9nam'] = ['Song 9']; f['\\xa9ART'] = ['X']; f['aART'] = ['Miles Davis']; f['\\xa9alb'] = ['Kind of Blue']; f.save(); return p
action = lossy_song
service('tidal').without_flac = lambda isrc: [song('9')] if isrc == 'ISRC9' else []
listing = listed(['s1', 's9'])
def add(quality='hifi', any_quality=True, place='library'):
    r = json.loads(worker.add(store, LINK, quality, False, any_quality))['request']; worker.start(store, r, place); return r
'''


def test_without_the_box_a_song_without_flac_fails(tmp_path):
    got = both_services(tmp_path, LACKING + "r = add(any_quality=False); go(); show([brief(r), len(phone.files)])")
    assert got == [['done_with_failures', 1, 1], 1]


def test_with_the_box_it_comes_in_the_best_there_is(tmp_path):
    got = both_services(tmp_path, LACKING + '''
r = add(); a = [go(), brief(r), places(), row(r)['sources']]; requested.clear(); again = add(); go(); show(a + [requested, brief(again)])
''')
    assert got[:2] == ['empty', ['done', 2, 0]]
    assert got[2] == [['Music/OrpheusDL/Miles Davis/Kind of Blue', '1.flac'], [HOME + 'Miles Davis/Kind of Blue', '9.m4a']]
    assert got[3] == {'qobuz': 1, 'tidal': 1} and got[4:] == [[], ['done', 2, 0]]


OTHER = '''
phone.publishOther = lambda path, folder, name: phone.publish(path, 'Other/' + folder, name)
phone.otherShown = lambda folder: 'Other/' + folder
'''


def test_the_owner_may_keep_what_is_not_flac_in_another_folder(tmp_path):
    got = both_services(tmp_path, LACKING + OTHER + '''
add(); go(); r = add('mp3'); go(); show([places(), row(r)['info']['saved']]);
''')
    home = HOME + 'Miles Davis/Kind of Blue'
    assert got == [[[home, '1.flac'], ['Other/' + home, '1.mp3'], ['Other/' + home, '9.m4a'], ['Other/' + home, '9.mp3']], 'Other/' + home]


def test_another_folder_that_is_not_there_stops_only_what_goes_in_it(tmp_path):
    got = world(tmp_path, '''
phone.otherTrouble = lambda: 'folder'
flac = ask(); a = [go(), brief(flac)]; r = ask(quality='mp3'); show(a + [go(), row(r)['state'], len(phone.files)])
''')
    assert got == ['empty', ['done', 3, 0], 'folder', 'waiting', 3]


def test_a_song_without_flac_comes_in_the_format_that_was_asked_for(tmp_path):
    got = both_services(tmp_path, LACKING + "r = add('aac'); go(); show([brief(r), places()])")
    home = HOME + 'Miles Davis/Kind of Blue'
    assert got == [['done', 2, 0], [[home, '1.m4a'], [home, '9.m4a']]]


def test_aac_that_arrives_is_made_into_the_mp3_that_was_asked_for(tmp_path):
    got = both_services(tmp_path, LACKING + '''
r = add('mp3'); go(); made = next(KEEP / (u + '.mp3') for u, f in phone.files.items() if f[1] == '9.mp3')
show([brief(r), round(MP3(made).info.bitrate, -3), ID3(made)['TIT2'].text])
''')
    assert got == [['done', 2, 0], 320000, ['Song 9']]


def test_a_flac_that_failed_is_not_replaced_by_something_worse(tmp_path):
    got = both_services(tmp_path, LACKING + '''
CATALOG['qobuz'].add('9'); service('tidal').without_flac = lambda isrc: looked.append('asked') or []
def action(self, i):
    if i == '9': raise RuntimeError('broken')
    return get_song(self, i)
r = add(); go(); show([brief(r), 'asked' in looked])
''')
    assert got == [['done_with_failures', 1, 1], False]


def test_a_flac_after_all_goes_to_the_library(tmp_path):
    got = both_services(tmp_path, LACKING + "action = get_song; r = add(); go(); show([brief(r), places()])")
    home = 'Music/OrpheusDL/Miles Davis/Kind of Blue'
    assert got == [['done', 2, 0], [[home, '1.flac'], [home, '9.flac']]]


def test_hi_res_comes_down_to_its_own_family(tmp_path):
    got = world(tmp_path, '''
a = []
for rate in (48000, 88200, 96000, 176400, 192000):
    p = os.path.join(HOME, f'{rate}.flac'); shutil.copy(FIXTURES / f'rate{rate}.flac', p)
    lossy._run(p, p[:-5] + '.mp3')
    a.append([MP3(p[:-5] + '.mp3').info.sample_rate, abs(MP3(p[:-5] + '.mp3').info.length - FLAC(p).info.length) < 0.01])
show(a)
''')
    assert got == [[48000, True], [44100, True], [48000, True], [44100, True], [48000, True]]
