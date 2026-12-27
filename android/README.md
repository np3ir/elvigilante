# elvigilante para Android / for Android

[Español](#español) · [English](#english)

## Español

Baja música en FLAC directo a tu teléfono desde Qobuz, TIDAL, Deezer y Apple Music, con tus propias cuentas.
Pegas un enlace, la app busca la misma canción en todos tus servicios y baja la mejor calidad.
También lee enlaces de Spotify.

**Necesitas:** Android 10 o más nuevo, un teléfono de 64 bits (arm64) y una suscripción en los servicios que uses.

### Instalar

1. En el teléfono, baja el archivo `.apk` de la [última versión](https://github.com/np3ir/elvigilante/releases/latest).
2. Ábrelo. Android te pedirá permiso para instalar apps desde ese sitio: acéptalo solo para tu navegador o tu gestor de archivos.
3. Abre **elvigilante** y toca un servicio para entrar en tu cuenta.

La app no está en Google Play. Google está empezando a exigir que los desarrolladores se verifiquen, también para apps
instaladas por fuera de la tienda. Eso puede añadir pasos o bloquear la instalación en algunos países.
Google lo explica [aquí](https://developer.android.com/developer-verification/guides).

### Usar

1. Pega un enlace, o usa "Compartir" desde la app de música y elige elvigilante.
2. Elige **Mejor calidad**, **CD**, **MP3 320** o **AAC 256** y toca **Bajar**.
3. En **Cambiar** eliges la carpeta, el orden de las carpetas y los nombres de los archivos.

Acepta canciones, álbumes, playlists y artistas. Los sellos, solo con enlaces de Qobuz.

**MP3 y AAC:** se convierten en el teléfono desde el FLAC en calidad CD, que no se queda. Conservan los datos (artista, ISRC, BPM, tono…) y la carátula, y lo que venga en Hi-Res baja a 44.1 o 48 kHz. Van con el resto de tu música, o en otra carpeta si la eliges en **Cambiar**. Nunca borran ni reemplazan tus FLAC.
**Si no hay FLAC, bajar la mejor que haya:** al marcarla, las canciones de un enlace de canción, álbum o playlist que ningún servicio tenga en FLAC bajan como las den TIDAL o Deezer, en el mismo lugar que MP3 y AAC.

**Videos (solo TIDAL):** elige **Videos** y pega el enlace de un artista o una playlist para bajar sus videos. El enlace de un
video se baja como video sin elegir nada. Se guardan en `Movies/OrpheusDL`, en carpetas por letra y artista (o en `Videos` dentro de tu carpeta). En **Dónde y cómo guardar** puedes marcar **Con enlaces de artista, bajar también sus videos**: salen dos pedidos, la música y los videos. Allí puedes elegir otra carpeta para los videos, sus carpetas y el nombre del archivo.
Para actualizar, instala el `.apk` nuevo encima: tus cuentas y tu música se quedan. Cuando hay una versión nueva, la app lo dice al abrirla y te da el enlace (se lo pregunta a GitHub cada 6 horas como mucho, sin enviar datos tuyos).

### Aviso

Este programa es solo para uso personal, educativo y de archivo. No está afiliado a Tidal, Qobuz, Deezer, Apple Music ni Spotify. Cada usuario debe asegurarse de cumplir los términos de servicio de esas plataformas y las leyes de derechos de autor de su país. Lo descargado es para uso personal y no se puede compartir ni redistribuir. El desarrollador no se hace responsable del mal uso de este programa.

---

## English

Download music in FLAC straight to your phone from Qobuz, TIDAL, Deezer and Apple Music, with your own accounts.
Paste a link and the app looks for the same song on all your services and downloads the best quality.
It also reads Spotify links.

**You need:** Android 10 or newer, a 64-bit (arm64) phone, and a subscription to the services you use.

### Install

1. On the phone, get the `.apk` file from the [latest release](https://github.com/np3ir/elvigilante/releases/latest).
2. Open it. Android asks for permission to install apps from that source: allow it only for your browser or file manager.
3. Open **elvigilante** and tap a service to sign in.

The app is not on Google Play. Google is starting to require developers to be verified, also for apps installed
from outside the store. That may add steps or block the install in some countries.
Google explains it [here](https://developer.android.com/developer-verification/guides).

### Use

1. Paste a link, or use "Share" in your music app and choose elvigilante.
2. Choose **Best quality**, **CD**, **MP3 320** or **AAC 256** and tap **Download**.
3. Under **Change** you choose the folder, how folders are arranged and how files are named.

It takes tracks, albums, playlists and artists. Labels, only from Qobuz links.

**MP3 and AAC:** converted on the phone from the CD quality FLAC, which is not kept. They keep the tags (artist, ISRC, BPM, key…) and the cover, and Hi-Res comes down to 44.1 or 48 kHz. They go with the rest of your music, or in another folder if you choose one under **Change**. They never delete or replace your FLAC.
**If there is no FLAC, take the best there is:** when ticked, the songs of a track, album or playlist link that no service has in FLAC come as TIDAL or Deezer give them, in the same place as MP3 and AAC.

**Videos (TIDAL only):** choose **Videos** and paste an artist or playlist link to get its videos. A video link downloads
the video whatever is chosen. They are saved in `Movies/OrpheusDL`, in folders by letter and artist (or in `Videos` inside your folder). **Where and how to save** lets you choose another folder for videos, their folders and the file name.
To update, install the new `.apk` on top: your accounts and music stay. When there is a new version, the app says so when you open it and gives you the link (it asks GitHub at most every 6 hours, and sends nothing about you).

### Warning

This app is for personal, educational, and archival purposes only. It is not affiliated with Tidal, Qobuz, Deezer, Apple Music or Spotify. Users must ensure their use complies with those services' terms of service and all applicable local copyright laws. Downloaded content is for personal use and may not be shared or redistributed. The developer assumes no responsibility for misuse of this app.

---

## Build it yourself

Needs JDK 17, the Android SDK (platform 36, build-tools 36.0.0) and Python 3.12.

```bash
python tools/fetch_orpheus.py   # packs this repository's OrpheusDL and services into the app
./gradlew assembleRelease       # unsigned unless signing/keystore.properties exists
```

The native pieces are already built; `native/` has their sources and build scripts
(`alac2flac`; `lossy`, which makes the MP3 with [LAME](https://lame.sourceforge.io) 3.100, LGPL; and [gamdl](https://github.com/glomatico/gamdl) 5.0, MIT, patched for Android).
The AAC is made by the encoder Android itself brings, so the app carries none.

To check the queue and the converters on a phone or emulator without an account:

```bash
./gradlew assembleRelease assembleReleaseAndroidTest   # install both, then:
adb shell am instrument -w com.elvigilante.orpheus.test/com.elvigilante.orpheus.DownloadsCheck
```
