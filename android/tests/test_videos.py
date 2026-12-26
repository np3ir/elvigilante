"""TIDAL videos: what a link lists, what is joined and where it is saved. No network."""
from conftest import run
from test_tidal import TIDAL

VIDEOS = TIDAL + '''
import videos
signed_in()
store = Store(os.path.join(HOME, 'queue.db'))
def video(i, title, **extra):
    return {'id': i, 'title': title, 'duration': 10, 'artist': {'id': 3, 'name': 'Ola'}, **extra}
MASTER = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=100,RESOLUTION=640x360
low.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=900,RESOLUTION=1920x1080
high.m3u8
"""
LIST = """#EXTM3U
#EXTINF:4,
one.ts
#EXTINF:4,
two.ts
#EXT-X-ENDLIST
"""
MANIFEST = base64.b64encode(json.dumps({'mimeType': 'application/vnd.apple.mpegurl',
                                        'urls': ['https://cdn/v/master.m3u8?t=1']}).encode()).decode()
for i in (1, 2):
    answers[f'videos/{i}/playbackinfopostpaywall'] = {'assetPresentation': 'FULL', 'manifest': MANIFEST}
    answers[f'videos/{i}'] = video(i, f'Clip {i}')
answers.update({'/v/master.m3u8': MASTER.encode(), '/v/high.m3u8': LIST.encode(),
                '/v/one.ts': b'ONE', '/v/two.ts': b'TWO'})

class Phone:
    wraps = True
    def __init__(self): self.saved = {}
    def stopping(self): return False
    def trouble(self): return ''
    def videoTrouble(self): return ''
    def changed(self): pass
    def exists(self, uri): return uri in self.saved
    def videoFolder(self): return 'Movies/OrpheusDL'
    def remux(self, source, target):
        if self.wraps: shutil.copy(source, target)
        return self.wraps
    def publishVideo(self, path, folder, name):
        self.saved[f'{folder}/{name}'] = open(path, 'rb').read().decode()
        return f'{folder}/{name}'

def add(link, quality='video'): return json.loads(worker.add(store, link, quality))
def state(): return store.snapshot()[0]
phone = Phone()
'''


def test_one_video_link_is_saved_in_the_best_quality_whatever_was_chosen(tmp_path):
    got = run(tmp_path, VIDEOS + '''
add('https://tidal.com/browse/video/1', 'hifi')
ended = worker.work(store, phone)
show([ended, phone.saved, state()['state'], state()['quality'], state()['info']['saved'], '/v/low.m3u8' in asked])
''')
    assert got == ['empty', {'O/Ola/Ola - Clip 1.mp4': 'ONETWO'}, 'done', 'video', 'Movies/OrpheusDL/O/Ola', False]


def test_an_artist_brings_only_videos_and_asks_first(tmp_path):
    got = run(tmp_path, VIDEOS + '''
answers['artists/3'] = {'name': 'Ola'}
answers['artists/3/videos'] = {'totalNumberOfItems': 2, 'items': [video(1, 'Clip 1'), video(2, 'Clip 2')]}
request = add('https://tidal.com/artist/3')['request']
asked_first = state()['state']
worker.start(store, request, 'library')
worker.work(store, phone)
worker.work(store, phone)
show([asked_first, sorted(phone.saved), state()['tracks_new'], state()['info']['songs']])
''')
    assert got == ['needs_ok', ['O/Ola/Ola - Clip 1.mp4', 'O/Ola/Ola - Clip 2.mp4'], 2, 2]


def test_a_playlist_brings_its_videos_and_a_phone_that_cannot_wrap_keeps_the_ts(tmp_path):
    got = run(tmp_path, VIDEOS + '''
pl = '12345678-1234-1234-1234-123456789012'
answers[f'playlists/{pl}'] = {'title': 'Mix'}
answers[f'playlists/{pl}/items'] = {'totalNumberOfItems': 2, 'items': [
    {'type': 'track', 'item': {'id': 9, 'title': 'Song'}}, {'type': 'video', 'item': video(1, 'Clip 1')}]}
phone.wraps = False
request = add(f'https://tidal.com/playlist/{pl}')['request']
worker.start(store, request, 'folder')
worker.work(store, phone)
show([sorted(phone.saved), state()['state']])
''')
    assert got == [['O/Ola/Ola - Clip 1.ts'], 'done']


def test_other_services_and_albums_have_no_videos(tmp_path):
    got = run(tmp_path, VIDEOS + '''
show([add('https://open.qobuz.com/track/52151405'), add('https://tidal.com/album/5'), store.snapshot()])
''')
    assert 'TIDAL' in got[0]['error'] and 'videos' in got[1]['error'] and got[2] == []


def test_an_encrypted_video_fails_and_leaves_nothing(tmp_path):
    got = run(tmp_path, VIDEOS + '''
answers['/v/high.m3u8'] = LIST.replace('#EXTM3U', '#EXTM3U\\n#EXT-X-KEY:METHOD=AES-128,URI="k"').encode()
answers['users/7/subscription'] = {'subscription': {'type': 'HIFI'}}
add('https://tidal.com/video/1')
worker.work(store, phone)
show([phone.saved, state()['state'], os.listdir(bridge.downloads()) if os.path.exists(bridge.downloads()) else []])
''')
    assert got == [{}, 'failed', []]


def test_the_chosen_folders_and_name(tmp_path):
    got = run(tmp_path, VIDEOS + '''
import naming
answers['videos/1'] = video(1, 'Clip 1', releaseDate='2001-05-04', artists=[{'name': 'Ola'}, {'name': 'Mar'}])
naming.choose_videos('', '')
add('https://tidal.com/video/1')
worker.work(store, phone)
naming.choose_videos('none', '{title} {release_date}')
add('https://tidal.com/video/2')
worker.work(store, phone)
show([sorted(phone.saved), state()['info']['saved']])
''')
    assert got == [['/Clip 2.mp4', 'O/Ola/(2001) Mar ／ Ola - Clip 1.mp4'], 'Movies/OrpheusDL']


def test_an_artist_link_also_asks_for_the_videos_when_the_owner_wants_them(tmp_path):
    got = run(tmp_path, VIDEOS + '''
answers['artists/3'] = {'name': 'Ola'}
answers['artists/3/videos'] = {'totalNumberOfItems': 1, 'items': [video(1, 'Clip 1')]}
answers['artists/3/albums'] = {'totalNumberOfItems': 1, 'items': [
    {'id': 7, 'title': 'Disco', 'artist': {'id': 3, 'name': 'Ola'}, 'numberOfTracks': 1, 'duration': 10}]}
link = 'https://tidal.com/artist/3'
json.loads(worker.add(store, link, 'hifi'))
without = [r['quality'] for r in store.snapshot()]
json.loads(worker.add(store, link, 'hifi', True))
show([without, sorted((r['quality'], r['state']) for r in store.snapshot())])
''')
    assert got == [['hifi'], [['hifi', 'needs_ok'], ['video', 'needs_ok']]]
