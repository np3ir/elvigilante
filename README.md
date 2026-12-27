# elvigilante

Download music in **FLAC (top quality)**, **MP3** or **AAC** from **Tidal, Qobuz, Deezer and Apple Music**, also starting from **Spotify** links.
Paste the link of an **artist, album, playlist or track** and it picks, track by track, the service with the **best FLAC**.
On Docker, Android and Windows.

Baja música en **FLAC (la mejor calidad)**, **MP3** o **AAC** de **Tidal, Qobuz, Deezer y Apple Music**, también a partir de enlaces de **Spotify**.
Pega el enlace de un **artista, álbum, playlist o canción** y elige, tema por tema, el servicio con el **mejor FLAC**.
En Docker, Android y Windows.

Mejora e integra OrpheusDL y otros proyectos · Improves and integrates OrpheusDL and other projects: **[CREDITS.md](CREDITS.md)**

**[English](#english) · [Español](#español)**

> You need your own accounts for those services (a subscription for hi-res).
> Necesitas tus propias cuentas de esos servicios (con suscripción para el hi-res).

> [!WARNING]
> This app is for personal, educational, and archival purposes only. It is not affiliated
> with Tidal, Qobuz, Deezer, Apple Music or Spotify. Users must ensure their use complies
> with those services' terms of service and all applicable local copyright laws. Downloaded
> content is for personal use and may not be shared or redistributed. The developer assumes
> no responsibility for misuse of this app.

> [!WARNING]
> **Aviso.** Este programa es solo para uso personal, educativo y de archivo. No está
> afiliado a Tidal, Qobuz, Deezer, Apple Music ni Spotify. Cada usuario debe asegurarse de
> cumplir los términos de servicio de esas plataformas y las leyes de derechos de autor de
> su país. Lo descargado es para uso personal y no se puede compartir ni redistribuir. El
> desarrollador no se hace responsable del mal uso de este programa.

---

## English

There are **three versions** of the same program. All of them are in the [latest release](https://github.com/np3ir/elvigilante/releases/latest).

First time? Follow the **[step-by-step tutorial](docs/TUTORIAL.md#english)**.

This program improves and integrates many people's work: **[credits](CREDITS.md#english)**.

| Version | Who it is for | How to install it |
|---|---|---|
| **Windows (original)** | You use the terminal and want every option | [Step by step, just below](#1-install-on-windows-step-by-step) |
| **elvigilante-aio** (Docker) | Windows, Mac, Linux or a NAS, all from the browser | Get `elvigilante-aio.zip` and follow the [guide](docs/AIO_GUIDE.md#english) |
| **elvigilante for Android** | Download music straight to your phone | Get the `.apk` and follow the [guide](android/README.md#english) |

### What it does

| | Docker | Android | Windows (`abq`) |
|---|---|---|---|
| Best FLAC among your services | Yes | Yes | Yes |
| MP3 320 and AAC 256, with tags and cover | Yes | Yes | Yes, with `--format mp3` or `--format aac` |
| Dolby Atmos (TIDAL links only) | Yes | No | Yes, with `--format atmos` |
| If there is no FLAC, the best there is | Yes | Yes | Yes, with `--any-if-no-flac` |
| TIDAL videos | Yes | Yes | Yes, with `orpheus videos` |
| **Watched**: what is new from your playlists and artists downloads by itself | Yes | No | No |
| Default format, and skipping in MP3 and AAC the songs you already have | Yes, in **Settings** | No | Skipping only, in `settings.json` |
| Notice when there is a new version | Yes | Yes | No |

MP3, AAC and Atmos go with the rest of your music, or in another folder if you prefer. They never replace your FLAC.

### 1) Install on Windows (step by step)

**Step A — install 3 programs** (once). Easiest: open **PowerShell** and paste:

```powershell
winget install Git.Git Python.Python.3.13 Gyan.FFmpeg
```

When it finishes, **close and reopen PowerShell** so it picks up what you installed.

> No `winget`? Download them by hand: [Git](https://git-scm.com/download/win),
> [Python 3.13](https://www.python.org/downloads/) (tick *"Add python.exe to PATH"*),
> [FFmpeg](https://www.gyan.dev/ffmpeg/builds/).

**Step B — download and install elvigilante.** Paste this in PowerShell:

```powershell
git clone https://github.com/np3ir/elvigilante.git
cd elvigilante
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

When it says **"Ready"**, **open a new terminal** and the commands work from any folder.

### 2) Add your accounts

Open the config file and fill in your details for each service:

```powershell
notepad "$HOME\elvigilante\config\settings.json"
```

Find the `"modules"` section and fill in the user/password or tokens for Qobuz,
Tidal, Deezer and/or Spotify. Save and close. (That file is private and is **not**
uploaded to GitHub.)

**Apple Music** signs in with one command instead. It asks for your Apple Account and,
if Apple sends one, the 6-digit code. The password is not stored:

```powershell
cd $HOME\elvigilante
.\.venv\Scripts\gamdl.exe auth
```

Every option in that file is explained in plain language here:
[docs/SETTINGS.md](docs/SETTINGS.md).

### 3) Use

**`orpheus`** — download whatever the link points to (track, album, playlist or artist):

```powershell
orpheus "https://open.qobuz.com/track/441053229"
```

**`abq`** — download an **artist, album, playlist or track** as the best FLAC,
searching all your services by ISRC (it picks, per track, where the best quality is):

```powershell
abq "https://tidal.com/artist/10411"              # a whole artist
abq "https://www.deezer.com/album/1603029"        # an album
abq "https://www.deezer.com/playlist/123456"      # a playlist
abq "https://tidal.com/browse/track/96594261"     # a single track
abq "https://open.spotify.com/playlist/6C6Es..."  # a Spotify playlist
```

A **Spotify** link works too: Spotify has no FLAC, so it's used only to read the
songs (by ISRC) and the audio is downloaded from your other services.

Tip: add `--dry` to **preview** what it would download, without downloading anything.

Choose quality (optional): `-q best` (default, the best) · `-q 24` (hi-res) · `-q 16` (CD).
Other formats (optional): `--format mp3` · `--format aac` · `--format atmos` (TIDAL links only). MP3 and AAC are converted from the FLAC, which is not kept.
To send them to another folder, or to skip the songs you already have in any format, in `config/settings.json` use `other_formats_folder` and
`other_formats_skip_owned` (`global` → `artist_best_quality`).
Full `abq` guide: [docs/ARTIST_BEST_QUALITY.md](docs/ARTIST_BEST_QUALITY.md).

Everything is saved to the folder in `download_path` (in the config). You can stop
with **Ctrl-C** anytime; running it again skips what's already downloaded.

**TIDAL videos** — every video of an artist or a playlist, or a single one:

```powershell
orpheus videos "https://tidal.com/artist/33005"
orpheus "https://tidal.com/browse/video/VIDEO_ID"
```

They are saved in your download folder, in `Videos\<letter>\<artist>`, named `(year) artists - title`. ffmpeg makes them `.mp4`; without it they stay `.ts`.
To change the place and the names, in `config/settings.json`: `general.video_download_path` (empty = `Videos` inside your download folder) and
`formatting.video_format` (default `{artist_initials}/{artist}/({release_year}) {artists} - {title}{explicit}`, as tiddl-elvigilante names them; pieces: `{artist} {artists} {artist_initials} {title} {release_year} {release_date} {explicit}`). `-o <folder>` changes it once.

**With the music.** To have an artist link download the artist's videos too, set `"download_videos": true` in `global` → `artist_downloading` (off by default). For links of other services the artist is looked up in TIDAL by name; among namesakes the one at least twice as popular is taken, and with no clear one, no videos.

**Names.** A guest named only in the title (`Song (feat. B)`) is added to the artists and leaves the title. An album by several artists goes in the folder of the main one; its tags keep them all.

### Update to the latest version

**Docker:** open **Start** (Iniciar). **Android:** install the new `.apk` on top. **Windows:**

If you installed it before the rename, your folder is called `orpheusdl`: use that name in the commands.

```powershell
cd $HOME\elvigilante
'qobuz','deezer','tidal','spotify','applemusic' | Where-Object { Test-Path "modules\$_\.git" } | ForEach-Object { New-Item -ItemType Directory -Force modules_old | Out-Null; Move-Item "modules\$_" modules_old }
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

The services (Qobuz, Tidal, Deezer, Spotify and Apple Music) now come with the code. The first line is only needed once, for an install made before that: it moves your old service folders to `modules_old`, which you can delete afterwards. Your accounts and settings are kept.

### If something doesn't work

- **"orpheus/abq not recognized"** → open a **new terminal** (or restart Windows Terminal).
- Put the URL **in quotes** and without brackets: `"https://..."`, not `[text](url)`.
- Install **FFmpeg** and open a new terminal if it asks for it.
- More help: [docs/WINDOWS_COMMAND.md](docs/WINDOWS_COMMAND.md) ·
  [manual install](docs/INSTALL_WINDOWS.md).

---

## Español

Hay **tres versiones** del mismo programa. Todas están en la [última versión publicada](https://github.com/np3ir/elvigilante/releases/latest).

¿Primera vez? Sigue el **[tutorial paso a paso](docs/TUTORIAL.md)**.

Este programa mejora e integra el trabajo de muchas personas: **[créditos](CREDITS.md#español)**.

| Versión | Para quién | Cómo se instala |
|---|---|---|
| **Windows (original)** | Usas la terminal y quieres todas las opciones | [Paso a paso, aquí abajo](#1-instalar-en-windows-paso-a-paso) |
| **elvigilante-aio** (Docker) | Windows, Mac, Linux o un NAS, todo desde el navegador | Baja `elvigilante-aio.zip` y sigue la [guía](docs/AIO_GUIDE.md#español) |
| **elvigilante para Android** | Bajar música directo al teléfono | Baja el `.apk` y sigue la [guía](android/README.md#español) |

### Qué hace

| | Docker | Android | Windows (`abq`) |
|---|---|---|---|
| El mejor FLAC entre tus servicios | Sí | Sí | Sí |
| MP3 320 y AAC 256, con los datos y la carátula | Sí | Sí | Sí, con `--format mp3` o `--format aac` |
| Dolby Atmos (solo enlaces de TIDAL) | Sí | No | Sí, con `--format atmos` |
| Si no hay FLAC, la mejor que haya | Sí | Sí | Sí, con `--any-if-no-flac` |
| Videos de TIDAL | Sí | Sí | Sí, con `orpheus videos` |
| **Vigilados**: lo nuevo de tus playlists y artistas baja solo | Sí | No | No |
| Formato por defecto, y saltar en MP3 y AAC las canciones que ya tienes | Sí, en **Ajustes** | No | Solo saltar, en `settings.json` |
| Aviso cuando hay una versión nueva | Sí | Sí | No |

MP3, AAC y Atmos van con el resto de tu música, o en otra carpeta si lo prefieres. Nunca reemplazan tus FLAC.

### 1) Instalar en Windows (paso a paso)

**Paso A — Instala 3 programas** (una sola vez). Lo más fácil: abre **PowerShell** y pega:

```powershell
winget install Git.Git Python.Python.3.13 Gyan.FFmpeg
```

Cuando termine, **cierra y vuelve a abrir PowerShell** (para que reconozca lo instalado).

> ¿No tienes `winget`? Descárgalos a mano: [Git](https://git-scm.com/download/win),
> [Python 3.13](https://www.python.org/downloads/) (marca *"Add python.exe to PATH"*),
> [FFmpeg](https://www.gyan.dev/ffmpeg/builds/).

**Paso B — Descarga e instala elvigilante.** Pega esto en PowerShell:

```powershell
git clone https://github.com/np3ir/elvigilante.git
cd elvigilante
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Al terminar dirá **"Ready"**. **Abre una terminal nueva** y ya puedes usar los comandos
desde cualquier carpeta.

### 2) Poner tus cuentas

Abre el archivo de configuración y escribe tus datos de cada servicio:

```powershell
notepad "$HOME\elvigilante\config\settings.json"
```

Busca la sección `"modules"` y rellena usuario/contraseña o tokens de Qobuz, Tidal,
Deezer y/o Spotify. Guarda y cierra. (Ese archivo es privado y **no** se sube a GitHub.)

**Apple Music** se conecta con un comando. Te pide tu cuenta de Apple y, si Apple lo
manda, el código de 6 dígitos. La contraseña no se guarda:

```powershell
cd $HOME\elvigilante
.\.venv\Scripts\gamdl.exe auth
```

Cada opción de ese archivo está explicada en lenguaje sencillo aquí:
[docs/SETTINGS.md](docs/SETTINGS.md).

### 3) Usar

**`orpheus`** — baja lo que sea del enlace (canción, álbum, playlist o artista):

```powershell
orpheus "https://open.qobuz.com/track/441053229"
```

**`abq`** — baja **artista, álbum, playlist o track** al mejor FLAC, buscando en todos
tus servicios por ISRC (elige, tema por tema, dónde está la mejor calidad):

```powershell
abq "https://tidal.com/artist/10411"              # artista completo
abq "https://www.deezer.com/album/1603029"        # un álbum
abq "https://www.deezer.com/playlist/123456"      # una playlist
abq "https://tidal.com/browse/track/96594261"     # un solo tema
abq "https://open.spotify.com/playlist/6C6Es..."  # una playlist de Spotify
```

Un enlace de **Spotify** también sirve: Spotify no tiene FLAC, así que solo se usa
para leer los temas (por ISRC) y el audio se baja de tus otros servicios.

Truco: añade `--dry` para **ver primero** qué bajaría, sin descargar nada.

Elegir calidad (opcional): `-q best` (por defecto, la mejor) · `-q 24` (hi-res) · `-q 16` (CD).
Otros formatos (opcional): `--format mp3` · `--format aac` · `--format atmos` (solo enlaces de TIDAL). MP3 y AAC se convierten del FLAC, que no se queda.
Para mandarlos a otra carpeta, o saltar las canciones que ya tengas en cualquier formato, en `config/settings.json` usa `other_formats_folder` y
`other_formats_skip_owned` (`global` → `artist_best_quality`).
Guía completa de `abq`: [docs/ARTIST_BEST_QUALITY.md](docs/ARTIST_BEST_QUALITY.md).

Todo se guarda en la carpeta que pusiste en `download_path` (en la config).
Puedes cortar con **Ctrl-C** cuando quieras; al volver a lanzarlo salta lo ya descargado.

**Videos de TIDAL** — todos los videos de un artista o de una playlist, o uno solo:

```powershell
orpheus videos "https://tidal.com/artist/33005"
orpheus "https://tidal.com/browse/video/ID_DEL_VIDEO"
```

Se guardan en tu carpeta de descargas, en `Videos\<letra>\<artista>`, con el nombre `(año) artistas - título`. Con ffmpeg quedan en `.mp4`; sin él, en `.ts`.
Para cambiar el sitio y los nombres, en `config/settings.json`: `general.video_download_path` (vacío = `Videos` dentro de tu carpeta de descargas) y
`formatting.video_format` (por defecto `{artist_initials}/{artist}/({release_year}) {artists} - {title}{explicit}`, igual que tiddl-elvigilante; piezas: `{artist} {artists} {artist_initials} {title} {release_year} {release_date} {explicit}`). `-o <carpeta>` lo cambia una vez.

**Con la música.** Para que un enlace de artista baje también sus videos, pon `"download_videos": true` en `global` → `artist_downloading` (apagado por defecto). Con enlaces de otros servicios se busca el artista en TIDAL por nombre; si hay varios iguales toma el que sea al menos el doble de popular, y si ninguno destaca no baja videos.

**Nombres.** Un invitado que solo aparezca en el título (`Canción (feat. B)`) pasa a los artistas y sale del título. Un álbum de varios artistas va en la carpeta del principal; sus etiquetas los conservan todos.

### Actualizar a la última versión

**Docker:** abre **Iniciar**. **Android:** instala el `.apk` nuevo encima. **Windows:**

Si lo instalaste antes del cambio de nombre, tu carpeta se llama `orpheusdl`: usa ese nombre en los comandos.

```powershell
cd $HOME\elvigilante
'qobuz','deezer','tidal','spotify','applemusic' | Where-Object { Test-Path "modules\$_\.git" } | ForEach-Object { New-Item -ItemType Directory -Force modules_old | Out-Null; Move-Item "modules\$_" modules_old }
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Los servicios (Qobuz, Tidal, Deezer, Spotify y Apple Music) ya vienen con el código. La primera línea solo hace falta una vez, en una instalación anterior a esto: mueve tus carpetas de servicios antiguas a `modules_old`, que después puedes borrar. Tus cuentas y ajustes se conservan.

### Si algo no funciona

- **"orpheus/abq no se reconoce"** → abre una **terminal nueva** (o reinicia Windows Terminal).
- Pega la URL **entre comillas** y sin corchetes: `"https://..."`, no `[texto](url)`.
- Instala **FFmpeg** y ábrelo en una terminal nueva si te lo pide.
- Más ayuda: [docs/WINDOWS_COMMAND.md](docs/WINDOWS_COMMAND.md) ·
  [instalación manual](docs/INSTALL_WINDOWS.md).

---

<details>
<summary><b>Technical details (advanced) · Detalles técnicos</b></summary>

A hardened, quality-first fork of [OrpheusDL](https://github.com/bascurtiz/OrpheusDL)
(based on OrfiTeam/OrpheusDL), tuned for **building a large, clean, high-quality
library automatically**, where correctness and account safety matter more than speed.

### What this fork adds
- **Per-service rate limiting** (`utils/rate_limit.py`, `modules.<svc>.rate_limit_rpm`):
  spaces API requests so an account is not flagged. `0` = disabled. Only metadata is
  paced; audio streams at full speed.
- **FLAC-only** (`global.codecs.flac_only`, default `true`): the modules refuse
  non-FLAC transfers. `abq --format atmos` and `--any-if-no-flac` lift it for that run only.
- **Cross-service ISRC de-duplication**: reuses an album folder when tracks match by
  ISRC (avoids `(2)/(3)` copies of the same recording).
- **Library-wide ISRC index** (opt-in): see [docs/DEDUPE_OPERATIONS.md](docs/DEDUPE_OPERATIONS.md)
  and [docs/DEDUPE_DESIGN.md](docs/DEDUPE_DESIGN.md).
- **Crash-safe config**: `settings.json` is written atomically with a `.bak` copy.
- **A-Z folder buckets by album artist**: `{artist_initials}` in a path template is the
  album artist's **literal first letter** — `The Weeknd` → `T` (no article stripping), and
  a track's featured guests never change the bucket (it follows `{album_artist}`, not the
  first credited artist). Pair them, e.g.
  `album_format = "{artist_initials}/{album_artist}/({release_year}) {name}"`, so every
  album by an artist lands under one letter.
- **Qobuz token precedence**: a token pasted into `settings.json`
  (`modules.qobuz.auth_token`) wins over any stale token cached in `loginstorage.bin`.
  When the token expires (~monthly), paste a fresh one into the config and it works
  immediately — nothing else to do. (Qobuz accounts that authenticate only by token/OAuth
  can't be auto-refreshed from email/password.)
- **`artist_best_quality.py` (command `abq`)**: any Tidal/Deezer/Qobuz/Apple Music link
  (artist/album/playlist/track) → best FLAC across your services by ISRC.
  Permanent options in `settings.json → global.artist_best_quality`. See
  [docs/ARTIST_BEST_QUALITY.md](docs/ARTIST_BEST_QUALITY.md).

### The two commands
`orpheus.cmd` and `abq.cmd` live in the install folder, which the installer adds to
PATH, so both commands work from anywhere. On Linux/macOS use the equivalents
`python orpheus.py <url>` / `python artist_best_quality.py <url>`.

### Service modules
Qobuz, Deezer, Tidal, Spotify and Apple Music are in `modules/`, part of this repository. See [CREDITS.md](CREDITS.md) for where each one comes from.

### Manual installation (Linux/macOS or without `install.ps1`)
```bash
git clone https://github.com/np3ir/elvigilante.git
cd elvigilante
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements-core.txt -r modules/applemusic/requirements.txt
python orpheus.py <url>            # the first run creates config/settings.json
```

### Key configuration (`config/settings.json`)
- `general.download_path` — library root (e.g. `Z:\`).
- `general.download_quality` — `lossless`.
- `codecs.flac_only` — refuse non-FLAC transfers.
- `global.artist_best_quality` — `abq` options (`default_quality`, `prefer_order`, …).
- `modules.<service>.rate_limit_rpm` — per-service request pacing.

### Créditos · Credits
Este programa no está escrito desde cero: mejora e integra el trabajo de otros. This program was not written from
scratch: it improves and integrates other people's work. Todo está en / everything is in **[CREDITS.md](CREDITS.md)**.
For personal, lossless, quality-first archival use — respect each platform's terms of service.

</details>
