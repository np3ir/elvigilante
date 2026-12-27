# Tutorial de elvigilante · elvigilante tutorial

**[Español](#español) · [English](#english)**

## Español

Este programa mejora e integra el trabajo de otros: [créditos](../CREDITS.md#español).

Baja música en FLAC, y videos de TIDAL, pegando un enlace. Necesitas **tus propias cuentas** con suscripción.

> Solo para uso personal, educativo y de archivo. No está afiliado a TIDAL, Qobuz, Deezer, Apple Music ni Spotify.
> Cumple los términos de cada servicio y las leyes de tu país. Lo descargado no se comparte ni se redistribuye.

### 1. Elige tu forma de usarlo

| Si quieres usarlo en... | Ve a | Dificultad |
|---|---|---|
| Un teléfono Android | [Android](#2-android) | La más fácil |
| Windows, Mac o Linux, con botones en el navegador | [Docker](#3-windows-mac-o-linux-con-el-navegador) | Fácil |
| Windows, escribiendo comandos | [Terminal](#4-windows-con-la-terminal) | Para quien quiere más control |

Servicios: **TIDAL, Qobuz, Deezer y Apple Music**. Con uno basta; con más, hay más posibilidades de encontrar la
mejor calidad. **Spotify** solo sirve para leer enlaces y playlists: la música se baja de los otros.

### 2. Android

#### Instalar
1. En el teléfono, abre la [última versión](https://github.com/np3ir/elvigilante/releases/latest) y baja el archivo `.apk`.
2. Ábrelo. Android pedirá permiso para instalar desde ahí: acéptalo solo para tu navegador o gestor de archivos.
3. Abre **elvigilante**, lee el aviso y acepta los permisos de notificaciones y batería, para que siga bajando
   con la pantalla apagada.

La app no está en Google Play. En algunos países Google puede añadir pasos o bloquear la instalación
([explicación de Google](https://developer.android.com/developer-verification/guides)).

#### Bajar música
1. Toca un servicio y entra en tu cuenta.
2. Pega un enlace, o en la app de música usa **Compartir** y elige elvigilante.
3. Elige **Mejor calidad** o **CD** y toca **Bajar**.
4. Si es un artista o una playlist, el pedido dice **Toca para confirmar**: revísalo y empieza.

<img src="tutorial/android-inicio.png" alt="Pantalla principal de la app" width="300">

#### Videos (solo TIDAL)
- **Solo videos:** elige **Videos** y pega el enlace de un artista o una playlist. El enlace de un video se baja sin elegir nada.
- **Música y videos juntos:** en **Cambiar → Dónde y cómo guardar**, marca **Con enlaces de artista, bajar también
  sus videos de TIDAL**. Cada enlace de artista crea dos pedidos, y confirmas cada uno.

#### Dónde quedan
La música en `Music/OrpheusDL` y los videos en `Movies/OrpheusDL`. En **Dónde y cómo guardar** cambias la
carpeta, el orden de las carpetas y el nombre de los archivos.

<img src="tutorial/android-guardar.png" alt="Dónde y cómo guardar: música" width="300"> <img src="tutorial/android-videos.png" alt="Dónde y cómo guardar: videos, con la casilla marcada" width="300">

**Actualizar:** instala el `.apk` nuevo encima. Tus cuentas y tu música se quedan.

### 3. Windows, Mac o Linux con el navegador

#### Instalar (una sola vez)
1. Instala [Docker Desktop](https://www.docker.com/products/docker-desktop/), ábrelo y espera a que diga **Running**.
   Si Windows dice que falta la virtualización, actívala en la BIOS ("Virtualization", "VT-x" o "SVM").
2. Baja [elvigilante-aio.zip](https://github.com/np3ir/elvigilante/releases/latest/download/elvigilante-aio.zip)
   y descomprímelo en una carpeta que no vayas a borrar.
3. Windows: doble clic en **Iniciar.bat**. Mac o Linux: en una Terminal en esa carpeta, `./iniciar.sh`.
4. Indica la **carpeta de tu música**. La primera vez tarda unos minutos.
5. Se abre **http://localhost:8765**. Esa página es el programa.

![Página Inicio](tutorial/docker-inicio.png)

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

En **Ajustes**, **Descargas a la vez** (de 1 a 4) reparte la lista entre varias descargas.

Con la casilla de videos de **Ajustes** puesta, las playlists de TIDAL también bajan sus videos. Cuando hay una
versión nueva, la página lo dice arriba.

La **música** puede estar en una carpeta compartida de la red. En Windows elígela en la ventana (también sirve una
unidad como `Z:`); en Mac o Linux escribe `//servidor/carpeta`. Iniciar te pide el usuario y la contraseña de esa
carpeta y los guarda solo en el archivo `.env` de tu equipo (Docker no admite comas en ellos).

¿Ya tenías el programa? Baja otra vez `elvigilante-aio.zip`, copia los archivos encima (conserva tu `.env`) y, para
que vuelva a preguntar, borra la línea `MUSIC_DIR` de `.env`. También puedes añadir `VIDEO_DIR="D:/Videos"`.

#### Conectar tus cuentas (página "Cuentas")

![Página Cuentas](tutorial/docker-cuentas.png)

| Servicio | Qué haces |
|---|---|
| TIDAL | **Conectar TIDAL**, abre el enlace e inicia sesión allí. |
| Qobuz | **Conectar Qobuz**, entra en la página de Qobuz y vuelves al programa. |
| Deezer | Correo y contraseña, o el ARL. Luego **Guardar y probar**. |
| Spotify | Opcional, solo para leer enlaces. |

**Apple Music** tiene su propia página. Escribe tu Apple ID y contraseña y pulsa **Iniciar sesión**; si llega un
código de 6 dígitos, escríbelo (tienes cinco minutos). La contraseña no se guarda. Apple cuenta el programa como
un dispositivo más, con un máximo de 10.

![Página Apple Music](tutorial/docker-apple.png)

#### Bajar
En **Inicio**, pega el enlace, elige la **Calidad** y pulsa **Descargar**. Puedes poner varios enlaces: bajan uno
detrás de otro, y **Cancelar** detiene uno sin borrar lo ya bajado. Lo que ya tienes no se vuelve a bajar.
La primera vez revisa tu biblioteca, y puede tardar.

Para videos, elige **Videos (solo TIDAL)** en la lista de calidad.

#### Ajustes

![Página Ajustes](tutorial/docker-ajustes.png)

- **Calidad por defecto** y **Servicios que se usan**.
- **Con enlaces de artista, bajar también sus videos de TIDAL:** márcala y pulsa **Guardar**.
- **Carpetas y nombres** de la música, y la carpeta y los nombres de los videos.

#### Actualizar, parar y volver a abrir
- **Actualizar:** vuelve a abrir Iniciar; busca la versión nueva y conserva tus cuentas.
- **Parar:** en una Terminal en la carpeta, `docker compose stop`.
- **Nunca** uses `docker compose down -v`: borra tus cuentas y la sesión de Apple.

### 4. Windows con la terminal

#### Instalar
Abre **PowerShell** y pega:

```powershell
winget install Git.Git Python.Python.3.13 Gyan.FFmpeg
```

Cierra y vuelve a abrir PowerShell. Luego:

```powershell
git clone https://github.com/np3ir/elvigilante.git
cd elvigilante
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Cuando diga **Ready**, abre una terminal nueva.

#### Cuentas
Las de TIDAL, Qobuz, Deezer y Spotify van en la sección `"modules"` de este archivo, que es privado:

```powershell
notepad "$HOME\elvigilante\config\settings.json"
```

Apple Music (te pide la cuenta y, si Apple lo manda, el código):

```powershell
cd $HOME\elvigilante
.\.venv\Scripts\gamdl.exe auth
```

#### Usar

| Quiero | Comando |
|---|---|
| Bajar un enlace | `orpheus "enlace"` |
| La mejor calidad entre todos mis servicios | `abq "enlace"` |
| Ver qué bajaría, sin bajar | `abq "enlace" --dry` |
| Calidad CD o 24 bits | `abq "enlace" -q 16` o `-q 24` |
| Guardar en otra carpeta, una vez | `abq "enlace" -o D:\Musica` |
| Los videos de un artista o playlist | `orpheus videos "enlace de TIDAL"` |

Pon el enlace siempre entre comillas. Con **Ctrl-C** cortas; al repetirlo, salta lo ya bajado.

#### Música y videos juntos
En `config\settings.json`, dentro de `"global"` → `"artist_downloading"`, pon `"download_videos": true`.

#### Actualizar

Si lo instalaste antes del cambio de nombre, tu carpeta se llama `orpheusdl`: usa ese nombre en los comandos.

```powershell
cd $HOME\elvigilante
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Si instalaste **antes de la versión 2.3.0**, una sola vez, antes del `git pull`:

```powershell
'qobuz','deezer','tidal','spotify','applemusic' | Where-Object { Test-Path "modules\$_\.git" } | ForEach-Object { New-Item -ItemType Directory -Force modules_old | Out-Null; Move-Item "modules\$_" modules_old }
```

### 5. Cómo quedan los archivos

- Música: `B/Bad Bunny/(2025) Nombre del álbum/`.
- Videos: `B/Bad Bunny/(año) artistas - título`, en `.mp4` (o `.ts` si no hay ffmpeg).
- Un invitado que solo aparece en el título (`feat. X`) pasa a los artistas.
- Un álbum de varios artistas va en la carpeta del principal; las etiquetas conservan todos.

**Videos de un enlace de Qobuz, Deezer o Apple Music:** el artista se busca en TIDAL por su nombre. Entre varios
con el mismo nombre se toma el claramente más popular; si ninguno destaca, no se bajan videos. Si tu artista es
poco conocido y comparte nombre con uno famoso, usa su enlace de TIDAL.

### 6. Si algo no funciona

| Qué pasa | Qué hacer |
|---|---|
| "orpheus / abq no se reconoce" | Abre una terminal nueva. |
| Pide FFmpeg | Instálalo y abre una terminal nueva. |
| Una cuenta da error | Revisa los datos y que la suscripción esté activa. |
| "Docker Desktop no está funcionando" | Ábrelo y espera a **Running**. |
| La página no responde | Espera un minuto y abre Iniciar otra vez. |
| El puerto 8765 está ocupado | Añade `AIO_PORT=8766` al archivo `.env` y abre Iniciar. |
| Quiero cambiar la carpeta de música (Docker) | Borra `.env` y abre Iniciar. |

Los videos de Apple Music no se bajan (están protegidos), y YouTube no está incluido.

---

## English

This program improves and integrates other people's work: [credits](../CREDITS.md#english).

Downloads music in FLAC, and TIDAL videos, from a link you paste. You need **your own accounts** with a subscription.

> For personal, educational and archival use only. Not affiliated with TIDAL, Qobuz, Deezer, Apple Music or Spotify.
> Follow each service's terms and your country's laws. Downloaded content is not to be shared or redistributed.

### 1. Choose how to use it

| If you want to use it on... | Go to | Difficulty |
|---|---|---|
| An Android phone | [Android](#2-android-phone) | The easiest |
| Windows, Mac or Linux, with buttons in the browser | [Docker](#3-windows-mac-or-linux-in-the-browser) | Easy |
| Windows, typing commands | [Terminal](#4-windows-terminal) | For more control |

Services: **TIDAL, Qobuz, Deezer and Apple Music**. One is enough; with more, there is a better chance of finding the
best quality. **Spotify** is only used to read links and playlists: the music comes from the others.

### 2. Android phone

#### Install
1. On the phone, open the [latest release](https://github.com/np3ir/elvigilante/releases/latest) and download the `.apk` file.
2. Open it. Android asks for permission to install from there: allow it only for your browser or file manager.
3. Open **elvigilante**, read the warning and accept the notification and battery permissions, so it keeps
   downloading with the screen off.

The app is not on Google Play. In some countries Google may add steps or block the installation
([Google's explanation](https://developer.android.com/developer-verification/guides)).

#### Download music
1. Tap a service and sign in to your account.
2. Paste a link, or use **Share** in the music app and pick elvigilante.
3. Choose **Best quality** or **CD** and tap **Download**.
4. For an artist or a playlist, the request says **Tap to confirm**: check it and start.

<img src="tutorial/android-inicio-en.png" alt="Main screen of the app" width="300">

#### Videos (TIDAL only)
- **Videos only:** choose **Videos** and paste the link of an artist or a playlist. A video link downloads without choosing anything.
- **Music and videos together:** in **Change → Where and how to save**, tick **With artist links, also download their
  TIDAL videos**. Each artist link makes two requests, and you confirm each one.

#### Where files go
Music in `Music/OrpheusDL` and videos in `Movies/OrpheusDL`. In **Where and how to save** you change the folder,
the order of the folders and the file names.

<img src="tutorial/android-guardar-en.png" alt="Where and how to save: music" width="300"> <img src="tutorial/android-videos-en.png" alt="Where and how to save: videos, box ticked" width="300">

**Update:** install the new `.apk` on top. Your accounts and music stay.

### 3. Windows, Mac or Linux in the browser

#### Install (once)
1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), open it and wait until it says **Running**.
   If Windows says virtualization is missing, enable it in the BIOS ("Virtualization", "VT-x" or "SVM").
2. Download [elvigilante-aio.zip](https://github.com/np3ir/elvigilante/releases/latest/download/elvigilante-aio.zip)
   and unzip it into a folder you will not delete.
3. Windows: double-click **Iniciar.bat**. Mac or Linux: in a Terminal in that folder, `./iniciar.sh`.
4. Give it your **music folder**. The first time takes a few minutes.
5. **http://localhost:8765** opens. That page is the program.

![Home page](tutorial/docker-inicio-en.png)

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

In **Settings**, **Downloads at once** (1 to 4) shares the list among several downloads.

With the videos box of **Settings** on, TIDAL playlists also download their videos. When a new version is out, the
page says so at the top.

The **music** can be in a shared network folder. On Windows pick it in the window (a drive such as `Z:` works too);
on Mac or Linux type `//server/folder`. Iniciar asks for that folder's user name and password and keeps them only in
the `.env` file on your computer (Docker cannot take commas in them).

Already had the program? Download `elvigilante-aio.zip` again, copy the files over it (keep your `.env`) and, to be
asked again, delete the `MUSIC_DIR` line from `.env`. You can also add `VIDEO_DIR="D:/Videos"`.

#### Connect your accounts ("Accounts" page)

![Accounts page](tutorial/docker-cuentas-en.png)

| Service | What you do |
|---|---|
| TIDAL | **Connect TIDAL**, open the link and sign in there. |
| Qobuz | **Connect Qobuz**, sign in on Qobuz's page and you come back to the program. |
| Deezer | Email and password, or the ARL. Then save and test. |
| Spotify | Optional, only to read links. |

**Apple Music** has its own page. Type your Apple ID and password and sign in; if a 6-digit code arrives, type it
(you have five minutes). The password is not kept. Apple counts the program as one more device, up to 10.

![Apple Music page](tutorial/docker-apple-en.png)

#### Download
On **Home**, paste the link, choose the **Quality** and press **Download**. You can queue several links: they run one
after another, and **Cancel** stops one without deleting what is already downloaded. What you have is not downloaded
again. The first time it reads your library, which can take a while.

For videos, choose **Videos (TIDAL only)** in the quality list.

#### Settings

![Settings page](tutorial/docker-ajustes-en.png)

- **Default quality** and **Services in use**.
- **With artist links, also download their TIDAL videos:** tick it and press **Save**.
- **Folders and names** for the music, and the folder and names of the videos.

#### Update, stop and open again
- **Update:** open Iniciar again; it gets the new version and keeps your accounts.
- **Stop:** in a Terminal in the folder, `docker compose stop`.
- **Never** run `docker compose down -v`: it deletes your accounts and the Apple session.

### 4. Windows terminal

#### Install
Open **PowerShell** and paste:

```powershell
winget install Git.Git Python.Python.3.13 Gyan.FFmpeg
```

Close and reopen PowerShell. Then:

```powershell
git clone https://github.com/np3ir/elvigilante.git
cd elvigilante
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

When it says **Ready**, open a new terminal.

#### Accounts
TIDAL, Qobuz, Deezer and Spotify go in the `"modules"` section of this file, which is private:

```powershell
notepad "$HOME\elvigilante\config\settings.json"
```

Apple Music (it asks for the account and, if Apple sends one, the code):

```powershell
cd $HOME\elvigilante
.\.venv\Scripts\gamdl.exe auth
```

#### Use

| I want | Command |
|---|---|
| Download a link | `orpheus "link"` |
| The best quality across all my services | `abq "link"` |
| See what it would download, without downloading | `abq "link" --dry` |
| CD quality or 24-bit | `abq "link" -q 16` or `-q 24` |
| Save to another folder, once | `abq "link" -o D:\Music` |
| The videos of an artist or playlist | `orpheus videos "TIDAL link"` |

Always put the link in quotes. **Ctrl-C** stops it; run it again and it skips what is already there.

#### Music and videos together
In `config\settings.json`, inside `"global"` → `"artist_downloading"`, set `"download_videos": true`.

#### Update

If you installed it before the rename, your folder is called `orpheusdl`: use that name in the commands.

```powershell
cd $HOME\elvigilante
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

If you installed **before version 2.3.0**, once, before the `git pull`:

```powershell
'qobuz','deezer','tidal','spotify','applemusic' | Where-Object { Test-Path "modules\$_\.git" } | ForEach-Object { New-Item -ItemType Directory -Force modules_old | Out-Null; Move-Item "modules\$_" modules_old }
```

### 5. How files are named

- Music: `B/Bad Bunny/(2025) Album name/`.
- Videos: `B/Bad Bunny/(year) artists - title`, as `.mp4` (or `.ts` without ffmpeg).
- A guest named only in the title (`feat. X`) moves to the artists.
- An album by several artists goes in the main artist's folder; the tags keep them all.

**Videos from a Qobuz, Deezer or Apple Music link:** the artist is looked up in TIDAL by name. Among namesakes the
clearly more popular one is taken; if none stands out, no videos are downloaded. If your artist is little known and
shares a name with a famous one, use their TIDAL link.

### 6. If something does not work

| What happens | What to do |
|---|---|
| "orpheus / abq is not recognized" | Open a new terminal. |
| It asks for FFmpeg | Install it and open a new terminal. |
| An account gives an error | Check the details and that the subscription is active. |
| "Docker Desktop is not running" | Open it and wait for **Running**. |
| The page does not answer | Wait a minute and open Iniciar again. |
| Port 8765 is taken | Add `AIO_PORT=8766` to the `.env` file and open Iniciar. |
| I want another music folder (Docker) | Delete `.env` and open Iniciar. |

Apple Music videos are not downloaded (they are protected), and YouTube is not included.
