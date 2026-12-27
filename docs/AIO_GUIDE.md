# El Vigilante — Descargas (elvigilante-aio)

[Español](#español) · [English](#english)

Guía en línea: https://djelvigilante.com/aio

---

## Español

Descarga canciones, álbumes, artistas y playlists en la mejor calidad (FLAC) de TIDAL, Qobuz, Deezer y Apple Music.
El programa busca la misma canción en tus servicios y baja la mejor versión.
Se usa desde el navegador, y solo hace falta instalar Docker Desktop.

**Usa tus propias cuentas.** Hace falta una suscripción activa en cada servicio con el que quieras descargar.
Tus contraseñas se quedan en tu computadora.

### 1. Instala Docker Desktop (solo la primera vez)

1. Descárgalo gratis: https://www.docker.com/products/docker-desktop/
   - **Windows 10/11**: el instalador normal. Si te pregunta, deja marcado "WSL 2".
   - **Mac**: elige "Apple Silicon" si tu Mac tiene chip M1, M2, M3 o M4. Elige "Intel" si es más viejo.
   - **Linux**: sigue las instrucciones de la misma página.
2. Ábrelo una vez y espera a que abajo diga **"Engine running"** o **"Running"**.
3. Si en Windows dice que falta la virtualización, actívala en la BIOS. Busca "Virtualization", "VT-x" o "SVM" y ponla en "Enabled".

### 2. Descarga el programa

1. Descarga **elvigilante-aio.zip** desde https://djelvigilante.com/aio.
2. Descomprímelo en una carpeta que no vayas a borrar, por ejemplo `Documentos\elvigilante-aio`.

### 3. Ábrelo

- **Windows**: doble clic en **Iniciar.bat**.
- **Mac / Linux**: abre una Terminal en esa carpeta y escribe `./iniciar.sh`.

La primera vez:
1. Te pide la **carpeta de tu música**. Las canciones se guardan ahí, ordenadas así: `B/Bad Bunny/(2025) Nombre del álbum/`.
2. Descarga el programa (tarda unos minutos solo la primera vez).
3. Abre la página **http://localhost:8765** en tu navegador. Esa página es el programa.

#### Videos aparte y música en la red

La primera vez, Iniciar pregunta si quieres **otra carpeta para los videos**. Si respondes que no, van a `Videos`
dentro de tu carpeta de música. La carpeta de videos tiene que estar en ese equipo.

También pregunta por una carpeta para las **letras**: si la das, se guardan ahí como archivos, con las mismas
carpetas que tu música (las sirven TIDAL y Deezer). Sin carpeta, no se guardan. En `.env` es `LYRICS_DIR`.

**Muchos a la vez:** pega en el cuadro toda tu lista, o cárgala desde un archivo `.txt`. Se toman los enlaces y se
ignora lo demás (por ejemplo `abq` o `;`). Se bajan uno tras otro; si uno falla, sigue con el próximo. La lista se
guarda: si reinicias el programa o la PC, continúa donde quedó.

**Quitar terminadas** (o la **×** de una tarjeta) limpia la lista; tu música no se toca.

Para ordenar la cola: **Bajar primero** en una tarjeta en espera, **Ver toda la cola** y su buscador, o marca **Poner al principio** al añadir un enlace.

En **Ajustes**, **Formato por defecto** vale para todo: sale elegido en Inicio, donde puedes cambiarlo en cada descarga, y así baja lo nuevo de **Vigilados**. Con Dolby Atmos, Vigilados baja también el FLAC, porque no todas las canciones tienen esa mezcla. **Descargas a la vez** (de 1 a 4) reparte la lista entre varias descargas.

Con la casilla de videos de **Ajustes** puesta, las playlists de TIDAL también bajan sus videos. Cuando hay una
versión nueva, la página lo dice arriba.

La **música** puede estar en una carpeta compartida de la red. En Windows elígela en la ventana (también sirve una
unidad como `Z:`); en Mac o Linux escribe `//servidor/carpeta`. Iniciar te pide el usuario y la contraseña de esa
carpeta y los guarda solo en el archivo `.env` de tu equipo (Docker no admite comas en ellos).

¿Ya tenías el programa? Baja otra vez `elvigilante-aio.zip`, copia los archivos encima (conserva tu `.env`) y, para
que vuelva a preguntar, borra la línea `MUSIC_DIR` de `.env`. También puedes añadir `VIDEO_DIR="D:/Videos"`.

### 4. Conecta tus cuentas (página "Cuentas")

Basta con una. Mientras más cuentas tengas, más posibilidades hay de encontrar la mejor calidad.

| Servicio | Qué pones |
|---|---|
| **TIDAL** | Pulsa "Conectar TIDAL", abre el enlace que aparece e inicia sesión allí. No escribes la contraseña en el programa. |
| **Qobuz** | Pulsa **Conectar Qobuz**, entra en la página de Qobuz y volverás al programa. |
| **Deezer** | Tu correo y contraseña. Otra opción es el "ARL" (un código de la sesión de Deezer en el navegador). |
| **Spotify** | Opcional. Solo sirve para leer enlaces y playlists de Spotify, no descarga de Spotify. |

Al pulsar "Guardar y probar", el programa comprueba la cuenta y te dice si funciona.

### 5. Apple Music (opcional, página "Apple Music")

Necesitas una cuenta de Apple con Apple Music activo. No hay que subir ningún archivo.

1. Escribe tu Apple ID y contraseña, y pulsa "Iniciar sesión". La contraseña solo se usa para entrar y no se guarda.
2. Si Apple te manda un código de 6 dígitos, escríbelo y pulsa "Enviar código". Tienes cinco minutos.

Apple cuenta este programa como un dispositivo más de tu cuenta, y permite un máximo de 10.
Si la sesión de Apple caduca, las descargas siguen con tus otros servicios. Vuelve a esta página para entrar otra vez.

**Si vienes de la versión 1:** ya no hace falta el archivo `.apkm`. Tus otras cuentas se conservan, pero en Apple tienes que entrar de nuevo.

### 6. Descarga música (página "Inicio")

1. Copia un enlace de TIDAL, Qobuz, Deezer, Apple Music o Spotify: una canción, un álbum, un artista o una playlist.
2. Pégalo, elige la calidad y pulsa **Descargar**.
3. Abajo ves el avance. Puedes poner varios enlaces y se bajan uno detrás de otro.

La primera vez, el programa revisa la música que ya tienes en tu carpeta, y eso puede tardar.
Lo que ya tienes no se vuelve a bajar.

### 7. Actualizar, cerrar y volver a abrir

- **Actualizar**: vuelve a abrir Iniciar.bat / iniciar.sh. Busca la versión nueva solo y conserva tus cuentas.
- **Cerrar**: puedes cerrar el navegador; el programa sigue en Docker sin molestar.
  Para pararlo del todo, en una Terminal dentro de la carpeta escribe `docker compose stop`.
- **Volver a abrir**: Iniciar.bat / iniciar.sh otra vez.

> **Nunca uses `docker compose down -v`.** Esa orden borra tus cuentas y la sesión de Apple.

### Usarlo en un NAS, desde tu red

Normalmente la página solo abre en el equipo donde corre. En un NAS, ábrela a tu red **con contraseña**, desde la carpeta donde está `compose.yaml` (con `red.sh` al lado):

```sh
sh red.sh 192.168.1.50      # la IP del NAS; te pide la contraseña (8 o más)
docker compose up -d
```

Luego entra en `http://192.168.1.50:8765` (el usuario puede ser cualquiera). Para cerrarla otra vez: `sh red.sh off`. La conexión no va cifrada: úsala solo en tu red de casa y no abras ese puerto en el router.

### Otros formatos

En **Inicio**, el selector **Formato** deja bajar en MP3 320, AAC o Dolby Atmos (solo enlaces de TIDAL). Quedan en tu biblioteca, en la misma carpeta del álbum: si ya tienes el FLAC, los dos conviven, ninguno reemplaza al otro y tener el MP3 no impide bajar el FLAC (los de Atmos llevan `(Atmos)` en el nombre). Si los prefieres aparte, en **Ajustes** elige **En otra carpeta** y ponle nombre: se crea dentro de tu carpeta de música, con las mismas carpetas de artista y álbum. Cambiarlo no mueve lo que ya bajaste. Con la casilla **En MP3 y AAC, no bajar las canciones que ya tengo en cualquier formato** se salta lo que ya está en tu biblioteca, también en Vigilados. Si conviertes tu música por tu cuenta, la reconoce si el archivo nuevo queda en la misma carpeta, con el mismo nombre y con su ISRC (en `.m4a`, el campo `----:com.apple.iTunes:ISRC`). El FLAC que se baja solo para convertir no se queda. Los AAC salen a 256 kbps; lo que venga en Hi-Res baja a 44.1 o 48 kHz, y los datos (ISRC, BPM, tono…) y la carátula se conservan. Si se detiene, al repetir el enlace sigue donde iba. Si una canción no se puede convertir, su FLAC queda en `_Errores de conversion`, fuera de los álbumes, y el motivo en `conversion_errors.log`. La casilla **Si no hay FLAC** baja la mejor versión que den TIDAL o Deezer (canción, álbum o playlist).

### Problemas frecuentes

| Qué pasa | Qué hacer |
|---|---|
| "No encuentro Docker" | Instala Docker Desktop (paso 1) y vuelve a abrir Iniciar. |
| "Docker Desktop no está funcionando" | Abre Docker Desktop y espera a "Running". En Windows revisa la virtualización en la BIOS. |
| "La página no respondió" | Espera un minuto y vuelve a abrir Iniciar. Si sigue, reinicia Docker Desktop. |
| Una cuenta dice "Error al entrar" | Revisa usuario y contraseña. Comprueba que la suscripción está activa. |
| Quiero cambiar la carpeta de música | Borra el archivo `.env` de la carpeta del programa y vuelve a abrir Iniciar. Te la pregunta otra vez. |
| El puerto 8765 está ocupado | En el archivo `.env` añade la línea `AIO_PORT=8766` y vuelve a abrir Iniciar. |

### Aviso

Este programa es solo para uso personal, educativo y de archivo. No está afiliado a Tidal, Qobuz, Deezer, Apple Music ni Spotify. Cada usuario debe asegurarse de cumplir los términos de servicio de esas plataformas y las leyes de derechos de autor de su país. Lo descargado es para uso personal y no se puede compartir ni redistribuir. El desarrollador no se hace responsable del mal uso de este programa.

---

## English

Download songs, albums, artists and playlists in the best quality (FLAC) from TIDAL, Qobuz, Deezer and Apple Music.
The program looks for the same song on your services and gets the best version.
You use it from your browser, and you only need to install Docker Desktop.

**Use your own accounts.** You need an active subscription on each service you want to download from.
Your passwords stay on your computer.

### 1. Install Docker Desktop (first time only)

1. Download it for free: https://www.docker.com/products/docker-desktop/
   - **Windows 10/11**: the normal installer. If it asks, keep "WSL 2" ticked.
   - **Mac**: pick "Apple Silicon" if your Mac has an M1, M2, M3 or M4 chip. Pick "Intel" if it is older.
   - **Linux**: follow the instructions on the same page.
2. Open it once and wait until the bottom says **"Engine running"** or **"Running"**.
3. If Windows says virtualization is missing, turn it on in the BIOS. Look for "Virtualization", "VT-x" or "SVM" and set it to "Enabled".

### 2. Download the program

1. Download **elvigilante-aio.zip** from https://djelvigilante.com/aio.
2. Unzip it into a folder you will keep, for example `Documents\elvigilante-aio`.

### 3. Open it

- **Windows**: double-click **Iniciar.bat**.
- **Mac / Linux**: open a Terminal in that folder and type `./iniciar.sh`.

The first time:
1. It asks for your **music folder**. Songs are saved there, sorted like this: `B/Bad Bunny/(2025) Album name/`.
2. It downloads the program (a few minutes, first time only).
3. It opens **http://localhost:8765** in your browser. That page is the program.

#### Separate videos and music on the network

The first time, Iniciar asks whether you want **another folder for videos**. If you say no, they go to `Videos`
inside your music folder. The videos folder has to be on that computer.

It also asks for a **lyrics** folder: if you give one, lyrics are saved there as files, in the same folders as your
music (TIDAL and Deezer serve them). Without a folder they are not saved. In `.env` it is `LYRICS_DIR`.

**Many at once:** paste your whole list in the box, or load it from a `.txt` file. The links are taken and the rest
is ignored (for example `abq` or `;`). They are downloaded one after another; if one fails, it goes on with the next.
The list is saved: if you restart the program or the computer, it continues where it stopped.

**Clear finished** (or the **×** on a card) tidies the list; your music is not touched.

To sort the queue: **Download next** on a waiting card, **Show the whole queue** and its search box, or tick **Put at the front** when adding a link.

In **Settings**, **Default format** applies to everything: it is already chosen on Home, where you can change it for each download, and what is new in **Watched** comes in it. With Dolby Atmos, Watched downloads the FLAC too, because not every song has that mix. **Downloads at once** (1 to 4) shares the list among several downloads.

With the videos box of **Settings** on, TIDAL playlists also download their videos. When a new version is out, the
page says so at the top.

The **music** can be in a shared network folder. On Windows pick it in the window (a drive such as `Z:` works too);
on Mac or Linux type `//server/folder`. Iniciar asks for that folder's user name and password and keeps them only in
the `.env` file on your computer (Docker cannot take commas in them).

Already had the program? Download `elvigilante-aio.zip` again, copy the files over it (keep your `.env`) and, to be
asked again, delete the `MUSIC_DIR` line from `.env`. You can also add `VIDEO_DIR="D:/Videos"`.

### 4. Connect your accounts ("Accounts" page)

One is enough. The more accounts you have, the better the chance of finding the best quality.

| Service | What you enter |
|---|---|
| **TIDAL** | Press "Connect TIDAL", open the link it shows and sign in there. You never type the password into the program. |
| **Qobuz** | Press **Connect Qobuz**, sign in on the Qobuz page and you will come back to the program. |
| **Deezer** | Your email and password. You can use the "ARL" instead (a code from your Deezer browser session). |
| **Spotify** | Optional. Only used to read Spotify links and playlists; nothing is downloaded from Spotify. |

When you press "Save and test", the program checks the account and tells you whether it works.

### 5. Apple Music (optional, "Apple Music" page)

You need an Apple Account with an active Apple Music plan. There is no file to upload.

1. Enter your Apple ID and password and press "Sign in". The password is only used to sign in and is not kept.
2. If Apple sends a 6-digit code, type it and press "Send code". You have five minutes.

Apple counts this program as one more device of your account, and allows 10 at most.
If the Apple session expires, downloads go on with your other services. Come back to this page to sign in again.

**Coming from version 1:** the `.apkm` file is no longer needed. Your other accounts are kept, but you have to sign in to Apple again.

### 6. Download music ("Home" page)

1. Copy a TIDAL, Qobuz, Deezer, Apple Music or Spotify link: a song, album, artist or playlist.
2. Paste it, choose the quality and press **Download**.
3. Progress shows below. You can add several links; they download one after another.

The first time, the program checks the music already in your folder, which can take a while.
Songs you already have are not downloaded again.

### 7. Update, close and open again

- **Update**: open Iniciar.bat / iniciar.sh again. It finds the new version by itself and keeps your accounts.
- **Close**: you can close the browser; the program keeps running quietly in Docker.
  To stop it completely, type `docker compose stop` in a Terminal inside the folder.
- **Open again**: Iniciar.bat / iniciar.sh again.

> **Never run `docker compose down -v`.** It deletes your accounts and the Apple session.

### Use it on a NAS, from your network

By default the page only opens on the machine it runs on. On a NAS, open it to your network **with a password**, from the folder that holds `compose.yaml` (with `red.sh` next to it):

```sh
sh red.sh 192.168.1.50      # the NAS's IP; it asks for the password (8 or more)
docker compose up -d
```

Then go to `http://192.168.1.50:8765` (any user name). To close it again: `sh red.sh off`. The connection is not encrypted: use it only on your home network and do not open that port on the router.

### Other formats

On **Home**, the **Format** list downloads MP3 320, AAC or Dolby Atmos (TIDAL links only). They go into your library, in the same album folder: if you already have the FLAC they live side by side, neither replaces the other, and having the MP3 does not stop the FLAC (Atmos files have `(Atmos)` in their name). If you prefer them apart, choose **In another folder** in **Settings** and name it: it is created inside your music folder, with the same artist and album folders. Changing it does not move what you already downloaded. The box **In MP3 and AAC, do not download songs I already have in any format** leaves out what is in your library, in Watched too. If you convert your music yourself, it is recognised when the new file is in the same folder, under the same name and with its ISRC (in `.m4a`, the `----:com.apple.iTunes:ISRC` field). A FLAC downloaded only to be converted is not kept. AAC files are 256 kbps; Hi-Res comes down to 44.1 or 48 kHz, and the tags (ISRC, BPM, key…) and the cover are kept. If it is stopped, the same link goes on where it was. If a song cannot be converted, its FLAC is kept in `_Errores de conversion`, away from the albums, and the reason in `conversion_errors.log`. The **If there is no FLAC** box takes the best version TIDAL or Deezer give (song, album or playlist).

### Common problems

| What happens | What to do |
|---|---|
| "Docker is not installed" | Install Docker Desktop (step 1) and open Iniciar again. |
| "Docker Desktop is not running" | Open Docker Desktop and wait for "Running". On Windows check virtualization in the BIOS. |
| "The page did not answer" | Wait a minute and open Iniciar again. If it persists, restart Docker Desktop. |
| An account says "Sign-in failed" | Check username and password. Check that the subscription is active. |
| I want another music folder | Delete the `.env` file in the program folder and open Iniciar again. It asks again. |
| Port 8765 is busy | Add the line `AIO_PORT=8766` to the `.env` file and open Iniciar again. |

### Warning

This app is for personal, educational, and archival purposes only. It is not affiliated with Tidal, Qobuz, Deezer, Apple Music or Spotify. Users must ensure their use complies with those services' terms of service and all applicable local copyright laws. Downloaded content is for personal use and may not be shared or redistributed. The developer assumes no responsibility for misuse of this app.
