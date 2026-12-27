"""Downloads in other formats than the library's FLAC: MP3, AAC, Dolby Atmos, or the best
there is when no service has a FLAC. They are downloaded to a work folder and delivered
under "_Otros formatos", apart from the library: the duplicate check never counts them,
so a lossy copy cannot stop the FLAC of the same song."""
import os
import shutil
import subprocess

FOLDER = '_Otros formatos'
LOSSY = {'mp3': ('.mp3', ['-c:a', 'libmp3lame', '-b:a', '320k', '-id3v2_version', '3']),
         'aac': ('.m4a', ['-c:a', 'aac', '-b:a', '256k'])}
NAMES = {'mp3': 'MP3', 'aac': 'AAC', 'atmos': 'Atmos', 'any': 'Sin FLAC'}
ATMOS_CODECS = {'eac3', 'ac4'}
AUDIO = {'.flac', '.m4a', '.mp3', '.ogg', '.opus', '.wav', '.aac', '.alac'}
SIDECARS = {'.lrc', '.jpg', '.png'}


def env_for_orpheus() -> dict:
    """What lets one orpheus.py run take something else than stereo FLAC."""
    return {'ORPHEUS_FLAC_ONLY': '0'}


def codec_of(path: str) -> str:
    return subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                           'stream=codec_name', '-of', 'csv=p=0', path],
                          capture_output=True, text=True).stdout.strip().strip(',')


def convert(source: str, target: str, fmt: str, run=subprocess.run):
    """Tags and cover go along. Written beside the target first: never half a file."""
    part = f'{target}.{os.getpid()}.part{LOSSY[fmt][0]}'     # two downloads may share a song
    cover = ['-map', '0:v?', '-c:v', 'copy', '-disposition:v', 'attached_pic']
    run(['ffmpeg', '-v', 'error', '-y', '-i', source, '-map', '0:a', *cover, '-map_metadata', '0',
         *LOSSY[fmt][1], part], check=True)
    os.replace(part, target)


def deliver(work: str, out_path: str, fmt: str, log, run=subprocess.run, codec=codec_of) -> int:
    """Takes what was downloaded in `work` to its place; returns how many songs got there.
    Nothing already there is overwritten. A song that fails stays out, and is said."""
    dest_root = os.path.join(out_path, FOLDER, NAMES[fmt])
    delivered, folders = 0, {}
    for folder, _dirs, names in os.walk(work):
        for name in sorted(names):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in AUDIO or name.startswith('.'):
                continue
            source = os.path.join(folder, name)
            rel = os.path.relpath(folder, work)
            try:
                root, new_ext = dest_root, ext
                if fmt == 'atmos' and codec(source) not in ATMOS_CODECS:
                    continue                      # this song has no Atmos mix
                if fmt == 'any' and ext.lower() == '.flac':
                    root = out_path               # it was a FLAC after all: to the library
                if fmt in LOSSY:
                    new_ext = LOSSY[fmt][0]
                target = os.path.normpath(os.path.join(root, rel, stem + new_ext))
                if os.path.exists(target):
                    log(f'• {name}: already there')
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if fmt in LOSSY and ext.lower() != new_ext:
                    convert(source, target, fmt, run)
                else:
                    shutil.move(source, target)
                delivered += 1
                folders[folder] = os.path.dirname(target)
            except (OSError, subprocess.SubprocessError) as e:
                log(f'⚠️ {name}: not delivered ({type(e).__name__})')
    for folder, target_folder in folders.items():     # lyrics and covers of what arrived
        for name in os.listdir(folder):
            if os.path.splitext(name)[1].lower() in SIDECARS:
                target = os.path.join(target_folder, name)
                if not os.path.exists(target):
                    shutil.copyfile(os.path.join(folder, name), target)
    return delivered
