# Créditos · Credits

**[Español](#español) · [English](#english)**

## Español

**Este programa no está escrito desde cero.** Es una mejora e integración, hecha por np3ir, de código y trabajo
que publicaron otras personas. El mérito de la base es de ellas.

### El programa base y sus servicios

| Parte | Autores | Origen |
|---|---|---|
| OrpheusDL, el núcleo | yarrm80s (OrfiDev / OrfiTeam); después bascurtiz | [OrfiTeam/OrpheusDL](https://github.com/OrfiTeam/OrpheusDL), [bascurtiz/OrpheusDL](https://github.com/bascurtiz/OrpheusDL) |
| Qobuz | yarrm80s y Dniel97; cambios de bascurtiz | [OrfiDev/orpheusdl-qobuz](https://github.com/OrfiDev/orpheusdl-qobuz), [bascurtiz/orpheusdl-qobuz](https://github.com/bascurtiz/orpheusdl-qobuz) |
| Deezer | uhwot; cambios de bascurtiz | [uhwot/orpheusdl-deezer](https://github.com/uhwot/orpheusdl-deezer), [bascurtiz/orpheusdl-deezer](https://github.com/bascurtiz/orpheusdl-deezer) |
| TIDAL | Dniel97 y yarrm80s, a partir de RedSea (redsudo); cambios de bascurtiz | [Dniel97/orpheusdl-tidal](https://github.com/Dniel97/orpheusdl-tidal), [bascurtiz/orpheusdl-tidal](https://github.com/bascurtiz/orpheusdl-tidal) |
| Spotify | bascurtiz | [bascurtiz/orpheusdl-spotify](https://github.com/bascurtiz/orpheusdl-spotify) |
| Apple Music | módulo de np3ir, que descarga con gamdl (glomatico) | [glomatico/gamdl](https://github.com/glomatico/gamdl) |

### tiddl

**[tiddl-elvigilante](https://github.com/np3ir/tiddl-elvigilante) es de np3ir.** Se hizo a partir de [tiddl](https://github.com/oskvr37/tiddl), de oskvr37.
Licencia [MIT](LICENSES/tiddl-MIT.txt) en tiddl-elvigilante; el tiddl original se publica hoy con Apache-2.0.

Parte del código de tiddl-elvigilante puede venir de otras fuentes que no quedaron anotadas. Si reconoces código tuyo, avisa en [Issues](https://github.com/np3ir/elvigilante/issues) y se añade el crédito.

| Qué viene de tiddl | Dónde está |
|---|---|
| **Código copiado de tiddl-elvigilante** (no está en el tiddl original): limpieza de nombres de archivos y carpetas, letra inicial y artistas sin repetir | `utils/strings.py` |
| El formato de nombres y carpetas de la música y los videos | `utils/utils.py`, `utils/tidal_videos.py` |
| La forma de frenar las peticiones para que TIDAL no bloquee la cuenta | `modules/tidal/tidal_api.py`, `utils/rate_limit.py` |

### streamrip y el recorrido anterior

Antes de tiddl-elvigilante, parte del manejo de nombres se hizo sobre [streamrip](https://github.com/nathom/streamrip) (nathom, GPL-3.0),
en [streamrip-elvigilante](https://github.com/np3ir/streamrip-elvigilante) y [track.py](https://github.com/np3ir/track.py).

También sirvieron, como programas usados y de los que se aprendió:
[Tidal-Media-Downloader](https://github.com/yaronzz/Tidal-Media-Downloader-PRO) (yaronzz), [zotify](https://github.com/zotify-dev/zotify),
[deemon](https://github.com/digitalec/deemon) (digitalec) y [QobuzDownloaderX](https://github.com/ImAiiR/QobuzDownloaderX) (AiiR).

### Código incluido o adaptado de otros proyectos

| Qué | De quién | Licencia |
|---|---|---|
| `utils/hires_check.py` (detecta hi-res falso) | BartolomeoRusso9, [SpotiFLAC-Module-Version](https://github.com/BartolomeoRusso9/SpotiFLAC-Module-Version) | [MIT](LICENSES/SpotiFLAC-MIT.txt) |
| Lectura de enlaces públicos de Spotify: el método | afkarxyz, [SpotiFLAC](https://github.com/afkarxyz/SpotiFLAC) | GPL-3.0 (proyecto de referencia) |
| `modules/spotify/librespot/core.py` | kokarare1212, [librespot-python](https://github.com/kokarare1212/librespot-python) | [Apache-2.0](LICENSES/librespot-python-Apache-2.0.txt) |
| `modules/tidal/mqa_identifier_python/` | Dniel97, [MQA-identifier-python](https://github.com/Dniel97/MQA-identifier-python), a partir de [MQA_identifier](https://github.com/purpl3F0x/MQA_identifier) (purpl3F0x) y [mqaid](https://github.com/redsudo/mqaid) (redsudo) | sin licencia; Apache-2.0; MIT |
| Apple Music en Android: gamdl 5.0 compilado para el teléfono | glomatico, [gamdl](https://github.com/glomatico/gamdl) | [MIT](LICENSES/gamdl-MIT.txt) |

### Bibliotecas y herramientas

| Nombre | Licencia |
|---|---|
| requests, aiofiles | Apache-2.0 |
| aiohttp | Apache-2.0 y MIT |
| mutagen (etiquetas de los archivos) | GPL-2.0 o posterior |
| Pillow | MIT-CMU |
| tqdm | MPL-2.0 y MIT |
| defusedxml | PSF |
| colorama, pycryptodome / pycryptodomex, protobuf, Jinja2, NumPy, soundfile | BSD |
| m3u8, filelock | MIT |
| ffmpeg-python | ver su proyecto |
| [Chaquopy](https://github.com/chaquo/chaquopy) (Python dentro de Android) | MIT |
| Jetpack Compose y AndroidX (la pantalla de Android) | Apache-2.0 |
| [Symphonia](https://github.com/pdeljanov/Symphonia) (lee ALAC, FLAC, AAC y MP3) | MPL-2.0 |
| [LAME](https://lame.sourceforge.io) 3.100, con [mp3lame-sys](https://github.com/DoumanAsh/mp3lame-sys) (crea los MP3 en Android; [cómo se compila](android/native/build_lossy.sh)) | [LGPL](LICENSES/LAME-LGPL.txt) |
| libFLAC, con libflac-sys (escribe FLAC) | BSD-3-Clause |
| [FFmpeg](https://ffmpeg.org) (se instala aparte; la imagen de Docker lo incluye) | LGPL / GPL |
| [fdkaac](https://github.com/nu774/fdkaac) (nu774), solo en la imagen de Docker: programa que crea los AAC | Zlib |
| [libfdk-aac](https://github.com/mstorsjo/fdk-aac) (Fraunhofer IIS), la usa fdkaac; [código fuente](https://sources.debian.org/src/fdk-aac/) | [Fraunhofer FDK AAC](LICENSES/fdk-aac-Fraunhofer.txt): no concede licencias de patentes |
| Python, Docker | sus propias licencias |

El servicio opcional [MusicLink](https://musiclink.one) se usa, con tu propia clave, para traducir enlaces.

### Licencias: lo que hay que saber

Los repositorios de OrpheusDL, de sus módulos y de MQA-identifier-python **no publican una licencia**. Aquí se les
da crédito, pero eso no equivale a un permiso de sus autores. Si eres autor de algo de esta lista y quieres que se
corrija o se retire, abre un aviso en [Issues](https://github.com/np3ir/elvigilante/issues).

TIDAL, Qobuz, Deezer, Apple Music y Spotify son marcas de sus dueños; este proyecto no está afiliado a ellos.

---

## English

**This program was not written from scratch.** It is np3ir's improvement and integration of code and work that
other people published. The credit for the foundation is theirs.

### The base program and its services

| Part | Authors | Source |
|---|---|---|
| OrpheusDL, the core | yarrm80s (OrfiDev / OrfiTeam); later bascurtiz | [OrfiTeam/OrpheusDL](https://github.com/OrfiTeam/OrpheusDL), [bascurtiz/OrpheusDL](https://github.com/bascurtiz/OrpheusDL) |
| Qobuz | yarrm80s and Dniel97; changes by bascurtiz | [OrfiDev/orpheusdl-qobuz](https://github.com/OrfiDev/orpheusdl-qobuz), [bascurtiz/orpheusdl-qobuz](https://github.com/bascurtiz/orpheusdl-qobuz) |
| Deezer | uhwot; changes by bascurtiz | [uhwot/orpheusdl-deezer](https://github.com/uhwot/orpheusdl-deezer), [bascurtiz/orpheusdl-deezer](https://github.com/bascurtiz/orpheusdl-deezer) |
| TIDAL | Dniel97 and yarrm80s, building on RedSea (redsudo); changes by bascurtiz | [Dniel97/orpheusdl-tidal](https://github.com/Dniel97/orpheusdl-tidal), [bascurtiz/orpheusdl-tidal](https://github.com/bascurtiz/orpheusdl-tidal) |
| Spotify | bascurtiz | [bascurtiz/orpheusdl-spotify](https://github.com/bascurtiz/orpheusdl-spotify) |
| Apple Music | module by np3ir, downloading with gamdl (glomatico) | [glomatico/gamdl](https://github.com/glomatico/gamdl) |

### tiddl

**[tiddl-elvigilante](https://github.com/np3ir/tiddl-elvigilante) is by np3ir.** It was made starting from [tiddl](https://github.com/oskvr37/tiddl), by oskvr37.
[MIT](LICENSES/tiddl-MIT.txt) license in tiddl-elvigilante; the original tiddl is published today under Apache-2.0.

Some of the code in tiddl-elvigilante may come from other sources that were not written down. If you recognize your code, say so in [Issues](https://github.com/np3ir/elvigilante/issues) and the credit will be added.

| What comes from tiddl | Where it is |
|---|---|
| **Code copied from tiddl-elvigilante** (not in the original tiddl): cleaning of file and folder names, initial letter, artists without repeats | `utils/strings.py` |
| The format of names and folders for music and videos | `utils/utils.py`, `utils/tidal_videos.py` |
| The way requests are slowed down so TIDAL does not block the account | `modules/tidal/tidal_api.py`, `utils/rate_limit.py` |

### streamrip and the road before

Before tiddl-elvigilante, part of the name handling was built on [streamrip](https://github.com/nathom/streamrip) (nathom, GPL-3.0),
in [streamrip-elvigilante](https://github.com/np3ir/streamrip-elvigilante) and [track.py](https://github.com/np3ir/track.py).

These also helped, as programs that were used and learned from:
[Tidal-Media-Downloader](https://github.com/yaronzz/Tidal-Media-Downloader-PRO) (yaronzz), [zotify](https://github.com/zotify-dev/zotify),
[deemon](https://github.com/digitalec/deemon) (digitalec) and [QobuzDownloaderX](https://github.com/ImAiiR/QobuzDownloaderX) (AiiR).

### Code included or adapted from other projects

| What | By | License |
|---|---|---|
| `utils/hires_check.py` (finds fake hi-res) | BartolomeoRusso9, [SpotiFLAC-Module-Version](https://github.com/BartolomeoRusso9/SpotiFLAC-Module-Version) | [MIT](LICENSES/SpotiFLAC-MIT.txt) |
| Reading public Spotify links: the method | afkarxyz, [SpotiFLAC](https://github.com/afkarxyz/SpotiFLAC) | GPL-3.0 (reference project) |
| `modules/spotify/librespot/core.py` | kokarare1212, [librespot-python](https://github.com/kokarare1212/librespot-python) | [Apache-2.0](LICENSES/librespot-python-Apache-2.0.txt) |
| `modules/tidal/mqa_identifier_python/` | Dniel97, [MQA-identifier-python](https://github.com/Dniel97/MQA-identifier-python), based on [MQA_identifier](https://github.com/purpl3F0x/MQA_identifier) (purpl3F0x) and [mqaid](https://github.com/redsudo/mqaid) (redsudo) | no license; Apache-2.0; MIT |
| Apple Music on Android: gamdl 5.0 built for the phone | glomatico, [gamdl](https://github.com/glomatico/gamdl) | [MIT](LICENSES/gamdl-MIT.txt) |

### Libraries and tools

| Name | License |
|---|---|
| requests, aiofiles | Apache-2.0 |
| aiohttp | Apache-2.0 and MIT |
| mutagen (file tags) | GPL-2.0 or later |
| Pillow | MIT-CMU |
| tqdm | MPL-2.0 and MIT |
| defusedxml | PSF |
| colorama, pycryptodome / pycryptodomex, protobuf, Jinja2, NumPy, soundfile | BSD |
| m3u8, filelock | MIT |
| ffmpeg-python | see its project |
| [Chaquopy](https://github.com/chaquo/chaquopy) (Python inside Android) | MIT |
| Jetpack Compose and AndroidX (the Android screen) | Apache-2.0 |
| [Symphonia](https://github.com/pdeljanov/Symphonia) (reads ALAC, FLAC, AAC and MP3) | MPL-2.0 |
| [LAME](https://lame.sourceforge.io) 3.100, through [mp3lame-sys](https://github.com/DoumanAsh/mp3lame-sys) (makes the MP3 files on Android; [how it is built](android/native/build_lossy.sh)) | [LGPL](LICENSES/LAME-LGPL.txt) |
| libFLAC, through libflac-sys (writes FLAC) | BSD-3-Clause |
| [FFmpeg](https://ffmpeg.org) (installed separately; the Docker image includes it) | LGPL / GPL |
| [fdkaac](https://github.com/nu774/fdkaac) (nu774), only in the Docker image: the program that makes the AAC files | Zlib |
| [libfdk-aac](https://github.com/mstorsjo/fdk-aac) (Fraunhofer IIS), used by fdkaac; [source code](https://sources.debian.org/src/fdk-aac/) | [Fraunhofer FDK AAC](LICENSES/fdk-aac-Fraunhofer.txt): it grants no patent licenses |
| Python, Docker | their own licenses |

The optional [MusicLink](https://musiclink.one) service is used, with your own key, to translate links.

### Licenses: what to know

The OrpheusDL repositories, its modules and MQA-identifier-python **publish no license**. They are credited here,
but that is not the same as permission from their authors. If you wrote something on this list and want it corrected
or removed, open a note in [Issues](https://github.com/np3ir/elvigilante/issues).

TIDAL, Qobuz, Deezer, Apple Music and Spotify are trademarks of their owners; this project is not affiliated with them.
