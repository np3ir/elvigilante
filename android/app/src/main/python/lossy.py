"""MP3 and AAC, and what arrives without being a FLAC. The rules and the tags are those of utils/other_formats.py, as
on the computer. There FFmpeg does the work; here LAME (native/lossy) makes the MP3 and Android itself the AAC."""
import ctypes
import os
import re
import wave
from types import SimpleNamespace

from bridge import both

FORMATS = {'mp3': '.mp3', 'aac': '.m4a'}
QUALITY = {'mp3': 'MP3 320', 'aac': 'AAC 256'}
_EASY = {'TIT2': 'TITLE', 'TPE1': 'ARTIST', 'TPE2': 'ALBUMARTIST', 'TALB': 'ALBUM', 'TCON': 'GENRE', 'TCOM': 'COMPOSER', 'TSRC': 'ISRC',
         'TBPM': 'BPM', 'TKEY': 'INITIALKEY', 'TCOP': 'COPYRIGHT', 'TPUB': 'PUBLISHER', 'TIT1': 'GROUPING'}
_DELAY = 2048            # samples of silence Android's AAC encoder (Fraunhofer's) puts before the song
_library = None


def shelf(what):
    """The folder of a format, or of 'any': what no service has in FLAC."""
    from utils.other_formats import FOLDER, NAMES
    return f'{FOLDER}/{NAMES[what]}'


def described(path):
    """The tags of a song under the names a FLAC gives them, and its covers, whatever kind of file it is."""
    if path.endswith('.flac'):
        from mutagen.flac import FLAC
        audio = FLAC(path)
        return SimpleNamespace(tags=list(audio.tags or []), pictures=audio.pictures, info=audio.info)
    return _of_mp3(path) if path.endswith('.mp3') else _of_m4a(path)


def _picture(mime, data):
    from mutagen.flac import Picture
    picture = Picture()
    picture.type, picture.mime, picture.data = 3, mime, data
    return picture


def _numbers(tags, number, total, values):
    for key, value in zip((number, total), values):
        if str(value).strip('0 '):
            tags.append((key, str(value)))


def _of_m4a(path):
    from mutagen.mp4 import MP4, MP4Cover
    from utils.other_formats import M4A_ATOMS
    audio, tags, pictures, names = MP4(path), [], [], {atom: name for name, atom in M4A_ATOMS.items()}
    for atom, values in (audio.tags or {}).items():
        if atom in names:
            tags += [(names[atom], str(value)) for value in values]
        elif atom.startswith('----:') and not atom.endswith(':iTunSMPB'):    # that one is about the file, not the song
            tags += [(atom.rsplit(':', 1)[1].upper(), bytes(value).decode(errors='replace')) for value in values]
        elif atom == 'covr':
            pictures = [_picture('image/png' if c.imageformat == MP4Cover.FORMAT_PNG else 'image/jpeg', bytes(c)) for c in values]
        elif atom == 'trkn':
            _numbers(tags, 'TRACKNUMBER', 'TOTALTRACKS', values[0])
        elif atom == 'disk':
            _numbers(tags, 'DISCNUMBER', 'TOTALDISCS', values[0])
        elif atom == 'rtng':
            tags.append(('ITUNESADVISORY', str(values[0])))
        elif atom == 'tmpo' and values[0] and '----:com.apple.iTunes:BPM' not in audio.tags:
            tags.append(('BPM', str(values[0])))
    return SimpleNamespace(tags=tags, pictures=pictures, info=audio.info)


def _of_mp3(path):
    from mutagen.mp3 import MP3
    audio, tags, pictures = MP3(path), [], []
    for frame in (audio.tags or {}).values():
        if frame.FrameID in _EASY:
            tags += [(_EASY[frame.FrameID], text) for text in frame.text]
        elif frame.FrameID == 'TXXX':
            tags += [(frame.desc.upper(), text) for text in frame.text]
        elif frame.FrameID == 'TDRC':
            tags += [('DATE', str(text)) for text in frame.text]
        elif frame.FrameID == 'TRCK':
            _numbers(tags, 'TRACKNUMBER', 'TOTALTRACKS', frame.text[0].split('/'))
        elif frame.FrameID == 'TPOS':
            _numbers(tags, 'DISCNUMBER', 'TOTALDISCS', frame.text[0].split('/'))
        elif frame.FrameID == 'COMM':
            tags += [('COMMENT', text) for text in frame.text]
        elif frame.FrameID == 'USLT':
            tags.append(('LYRICS', frame.text))
        elif frame.FrameID == 'APIC':
            pictures.append(_picture(frame.mime, frame.data))
    return SimpleNamespace(tags=tags, pictures=pictures, info=audio.info)


def convert(path, fmt, to_aac):
    """The song at `path` in another format, beside it; `path` is only read. Something wrong is a RuntimeError and leaves
    nothing. `to_aac(wav, m4a)` is Android's encoder: '' or what went wrong."""
    from utils import other_formats
    source = described(path)
    stem = os.path.splitext(path)[0]
    made, wav = stem + FORMATS[fmt], stem + '.wav'
    try:
        if fmt == 'mp3':
            _run(path, made)
            _first_tags(made, source)
            other_formats._tag_mp3(made, source)
        else:
            _run(path, wav)
            problem = str(to_aac(wav, made) or '')
            if problem:
                raise RuntimeError(both(f'Android no pudo crear el AAC ({problem})', f'Android could not make the AAC ({problem})'))
            other_formats._tag_m4a(made, source)
            _gapless(made, wav)
        if abs(described(made).info.length - source.info.length) > 0.5:
            raise RuntimeError(both('La conversión quedó incompleta', 'The conversion is incomplete'))
        return made
    except BaseException:
        if os.path.exists(made):
            os.remove(made)
        raise
    finally:
        if os.path.exists(wav):
            os.remove(wav)


def _gapless(path, wav):
    """Says where the song starts and ends inside the AAC, as iTunes does, so players skip the silence around it."""
    from mutagen.mp4 import MP4
    with wave.open(wav) as sound:
        length, rate = sound.getnframes(), sound.getframerate()
    audio = MP4(path)
    after = round(audio.info.length * rate) - _DELAY - length
    if after < 0:
        raise RuntimeError(both('La conversión quedó incompleta', 'The conversion is incomplete'))
    audio['----:com.apple.iTunes:iTunSMPB'] = [(f' 00000000 {_DELAY:08X} {after:08X} {length:016X}' + ' 00000000' * 8).encode()]
    audio.save()


def _run(source, target):
    global _library
    if _library is None:
        _library = ctypes.CDLL(os.environ.get('LOSSY', 'liblossy.so'))
    why = ctypes.create_string_buffer(300)
    if _library.lossy(os.fsencode(source), os.fsencode(target), why, ctypes.c_size_t(len(why))):
        text = why.value.decode(errors='replace')
        raise RuntimeError(both(f'No se pudo convertir ({text})', f'It could not be converted ({text})'))


def _first_tags(path, source):
    """What FFmpeg writes on the computer before other_formats._tag_mp3 goes over it."""
    from mutagen import id3
    from utils.other_formats import _tags_of
    tags, mp3 = _tags_of(source), id3.ID3()
    frames = {name: frame for frame, name in _EASY.items()}
    totals = {'TRACKNUMBER': ('TRCK', 'TOTALTRACKS'), 'DISCNUMBER': ('TPOS', 'TOTALDISCS')}
    for key, values in tags.items():
        if key in totals:
            frame, total = totals[key]
            mp3.add(getattr(id3, frame)(encoding=3, text='/'.join([values[0], *tags.get(total, [])[:1]])))
        elif key == 'DATE':
            mp3.add(id3.TDRC(encoding=3, text=[values[0]]))
        elif key in frames:
            mp3.add(getattr(id3, frames[key])(encoding=3, text=['; '.join(values)]))
        elif key not in ('COMMENT', 'LYRICS', 'TOTALTRACKS', 'TOTALDISCS') and re.fullmatch(r'[ -~]+', key):
            mp3.add(id3.TXXX(encoding=3, desc=key, text=['; '.join(values)]))
    for picture in source.pictures:
        mp3.add(id3.APIC(encoding=0, mime=picture.mime, type=picture.type, desc=picture.desc, data=picture.data))
    mp3.update_to_v23()
    mp3.save(path, v1=0, v2_version=3)
