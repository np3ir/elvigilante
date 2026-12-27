"""Runs inside the app, on the phone. See DownloadsCheck.kt."""
import json
import os
import shutil
import time


def check(phone, work):
    import bridge
    import worker
    from mutagen.flac import FLAC
    from orpheus.music_downloader import Downloader
    from store import Store

    module = bridge.service('qobuz').module()
    module.session.auth_token = 'fake'
    module.session.api_call = lambda endpoint, params=None, **_: (
        {'id': params['track_id'], 'title': 'Song', 'isrc': 'ZZCHECK' + params['track_id'], 'performer': {'name': 'X'}}
        if endpoint == 'track/get' else {})
    source, kept = {}, []

    def download(self, track_id, *_, **__):
        path = os.path.join(bridge.downloads(), track_id + '.flac')
        shutil.copy(source['path'], path)
        audio = FLAC(path)
        audio.update({'title': 'Prueba ' + track_id, 'artist': ['Uno', 'Dos'], 'albumartist': 'elvigilante prueba', 'album': 'Prueba', 'date': '2021',
                      'tracknumber': '1', 'isrc': 'ZZCHECK' + track_id, 'bpm': '127.5', 'key': 'Am'})
        audio.save()
        return path
    Downloader.download_track = download
    database = os.path.join(work, 'check.db')
    store = Store(database)
    result = []
    for quality in ('lossless', 'mp3', 'aac'):
        for name in sorted(n for n in os.listdir(work) if n.endswith('.flac')):
            source['path'] = os.path.join(work, name)
            track = str(1000 + len(result))
            request = store.add_request('qobuz', 'track', track, name, quality, [
                {'kind': 'track', 'id': track, 'title': name, 'artist': 'X', 'artist_filter': None, 'place': 'library'}], False, {})
            began = time.time()
            ended = worker.work(store, phone)
            state = next(r for r in store.snapshot() if r['id'] == request)
            found = store._one('SELECT uri FROM file WHERE track_id = ?', track)
            result.append([quality, name, ended, state['state'], state['info'].get('saved'), round(time.time() - began, 2),
                           [f['reason'] for f in store.failures(request)], bool(found and phone.exists(found['uri']))])
    return '\n' + '\n'.join(json.dumps(row, ensure_ascii=False) for row in result)
