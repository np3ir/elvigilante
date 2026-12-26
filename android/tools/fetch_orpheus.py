"""Build app/src/main/assets/orpheus.zip from this repository, as it is now."""
import hashlib
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / 'android/app/src/main/assets/orpheus.zip'
# What the app takes. Spotify: only the reader of its public page, nothing that downloads or uses an account.
KEEP = ('orpheus', 'utils', 'modules/__init__.py', 'artist_best_quality.py',
        'modules/qobuz', 'modules/tidal', 'modules/deezer', 'modules/applemusic')
AS = {'modules/spotify/spotify_embed_api.py': 'utils/spotify_embed_api.py'}


def main():
    listed = subprocess.run(['git', 'ls-files', '-z', '--', *KEEP, *AS], cwd=ROOT, check=True, capture_output=True).stdout
    names = sorted(filter(None, listed.decode().split('\0')))
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    version = hashlib.sha256()
    with zipfile.ZipFile(TARGET, 'w', zipfile.ZIP_DEFLATED) as out:
        for name in names:
            data = (ROOT / name).read_bytes()
            out.writestr(AS.get(name, name), data)
            version.update(f'{name} {hashlib.sha256(data).hexdigest()}\n'.encode())
        out.writestr('VERSION', version.hexdigest())  # the app unpacks again when it changes
    print(TARGET, len(names), 'files', TARGET.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
