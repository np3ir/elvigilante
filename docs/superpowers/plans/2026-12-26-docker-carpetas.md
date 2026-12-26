# Carpetas en Docker (etapa 3, parte 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** en Docker, música y videos en carpetas distintas, y la música en una carpeta compartida de la red.

**Architecture:** `compose.yaml` gana un montaje `/videos`; un segundo archivo, `compose.red.yaml`, reemplaza `/music`
por un volumen CIFS. Los lanzadores preguntan y escriben `.env`; la página usa `/videos` como raíz de los videos
cuando hay carpeta propia.

**Tech Stack:** Docker Compose, FastAPI (`aio/`), PowerShell 5.1, bash.

**Spec:** `docs/superpowers/specs/2026-12-26-solo-docker-design.md`

## Global Constraints

- Quien ya usa Docker no tiene que tocar nada: sin `VIDEO_DIR` ni red, todo funciona como en 2.3.0.
- El usuario y la contraseña del recurso los escribe su dueño; quedan solo en `.env`, nunca en el repo ni en registros.
- Nunca `docker compose down -v` (borra las cuentas).
- Lanzadores compatibles con Windows PowerShell 5.1 y bash de Mac y Linux.
- Todo texto que ve el usuario y toda guía van en español e inglés.
- Probar con: `$TEMP/aiovenv/Scripts/python.exe -m pytest -q aio/tests` (13 fallos previos en Windows).

## Review Focus

- Contraseña con `$`, espacios o `'`: llega igual al montaje. Con `,` (no cabe en las opciones CIFS): se rechaza con un mensaje claro.
- Contraseña equivocada o servidor apagado: se ve un mensaje que lo dice, no "La página no respondió".
- Carpeta con espacios o acentos (`VIDEOS MUSICALES`): se monta.
- Quitar `VIDEO_DIR` después de usarlo: los videos vuelven a `/music/Videos`, no quedan apuntando a `/videos`.
- Unidad asignada (`Z:`): se reconoce como red y se convierte a `//servidor/recurso/subcarpeta`.

---

### Task 1: La página usa la carpeta de videos

**Files:**
- Modify: `aio/app.py` (`create_app`, `app_from_env`, `ajustes`, `save_videos`), `aio/i18n.py`, `aio/templates/ajustes.html`
- Test: `aio/tests/test_videos.py`

**Interfaces:**
- Consumes: variable `AIO_VIDEO_DIR` (no vacía = hay carpeta propia, montada en `/videos`).
- Produces: `create_app(data_dir, music_dir, abq_cmd, ..., videos_dir: Path | None = None)`.

- [ ] **Step 1: Write the failing tests** (con las fixtures de `conftest.py`)
  - `test_own_video_folder_is_the_default`: con `videos_dir`, al arrancar `general.video_download_path == str(videos_dir)`.
  - `test_video_folder_is_inside_the_videos_dir`: `POST /api/videos` con `folder='Clips'` guarda `str(videos_dir / 'Clips')`; con `''` guarda `str(videos_dir)`.
  - `test_without_videos_dir_a_saved_videos_path_is_cleared`: ajustes con la ruta de `videos_dir` anterior y arranque sin él: queda `''`.
  - `test_without_videos_dir_nothing_changes`: ruta `str(music_dir / 'Clips')` se conserva.
- [ ] **Step 2: Run** `pytest -q aio/tests/test_videos.py`; expected: fallan por `videos_dir` desconocido.
- [ ] **Step 3: Implement.** Raíz de videos = `videos_dir or music_dir`; ajuste al arrancar con `settingsfile.update`; el texto de la carpeta en Ajustes dice dentro de cuál está (clave nueva en `i18n.py`, es y en). `app_from_env` pasa `Path('/videos')` si `AIO_VIDEO_DIR`.
- [ ] **Step 4: Run** `pytest -q aio/tests`; expected: los nuevos pasan y ningún fallo nuevo.
- [ ] **Step 5: Commit** `Docker: carpeta propia para videos`.

### Task 2: Compose monta videos y red

**Files:**
- Modify: `docker/aio/compose.yaml`, `docker/aio/Dockerfile` (crear `/videos` con dueño 1000), `.github/workflows/aio-image.yml` (el zip incluye `compose.red.yaml`)
- Create: `docker/aio/compose.red.yaml`
- Test: `docker/aio/tests/test_compose.sh`

**Interfaces:**
- Produces, en `.env`: `VIDEO_DIR`; para la red `SMB_HOST`, `SMB_PATH` (recurso[/subcarpeta]), `SMB_USER`, `SMB_PASSWORD`,
  `COMPOSE_PATH_SEPARATOR=,`, `COMPOSE_FILE=compose.yaml,compose.red.yaml`, `MUSIC_DIR=.` (sin uso, `compose.yaml` lo exige).

- [ ] **Step 1: Write the failing checks** sobre la salida de `docker compose config`:
  - sin `VIDEO_DIR`: `/videos` sale de la carpeta de música y `AIO_VIDEO_DIR` está vacío;
  - con `VIDEO_DIR="D:/VIDEOS MUSICALES"`: `/videos` sale de ella y `AIO_VIDEO_DIR` no está vacío;
  - con las variables de red: `/music` es el volumen `music_share` (`type: cifs`, `device: //host/recurso`), y no queda el montaje local.
- [ ] **Step 2: Run** `bash docker/aio/tests/test_compose.sh`; expected: FAIL.
- [ ] **Step 3: Implement.** En `compose.yaml`: `"${VIDEO_DIR:-${MUSIC_DIR}}:/videos"` y `environment: AIO_VIDEO_DIR: "${VIDEO_DIR:-}"`. En `compose.red.yaml`: volumen `music_share` con `driver_opts` `o: addr, username, password, uid=1000, gid=1000, iocharset=utf8`.
- [ ] **Step 4: Run** el mismo script; expected: PASS.
- [ ] **Step 5: Commit** `Docker: montaje de videos y de música en la red`.

### Task 3: Los lanzadores preguntan las carpetas

**Files:**
- Modify: `docker/aio/iniciar.ps1`, `docker/aio/iniciar.sh`
- Test: `docker/aio/tests/test_launcher.ps1`, `docker/aio/tests/test_launcher.sh`

**Interfaces:**
- Consumes: las variables de `.env` de la Task 2.
- Produces: `Set-EnvValue -Dir -Name -Value` / `set_env dir name value` (reemplazan la línea; valor literal);
  `ConvertTo-Share -Path` / `to_share path` → `@{Host;Path}` / `host path`, o nada si es local.

- [ ] **Step 1: Write the failing tests**
  - `ConvertTo-Share '\\Servidor\server\Music'` → Host `Servidor`, Path `server/Music`; `'Z:\'` con la unidad asignada simulada → igual; `'K:\'` → nada.
  - `to_share '//nas/musica/a b'` y `'smb://nas/musica/a b'` → `nas`, `musica/a b`; `/home/x/Music` → nada.
  - `set_env` con `p$ a'b` y luego `docker compose config`: la contraseña sale idéntica.
  - contraseña con `,` → la función de validación la rechaza.
- [ ] **Step 2: Run** los dos scripts de prueba; expected: FAIL.
- [ ] **Step 3: Implement.** Solo la primera vez (sin `MUSIC_DIR`): carpeta de música; si es de red, pedir usuario y contraseña (`Read-Host -AsSecureString`, `read -rs`); preguntar si quiere otra carpeta para videos (Enter = no). Si `docker compose up` falla con red, decir que se revise servidor, usuario y contraseña. Si cambian los datos de red, quitar solo el volumen `music_share` (`docker compose down` sin `-v`, `docker volume rm elvigilante-aio_music_share`).
- [ ] **Step 4: Run** los dos scripts; expected: PASS.
- [ ] **Step 5: Commit** `Docker: Iniciar pregunta música, videos y red`.

### Task 4: Guías

**Files:**
- Modify: `docs/AIO_GUIDE.md`, `docs/TUTORIAL.md`, `docker/aio/LEEME.txt`

- [ ] **Step 1:** En es y en: carpeta de videos, carpeta de red, y que borrar la línea `MUSIC_DIR` de `.env` hace que vuelva a preguntar.
- [ ] **Step 2: Run** `grep -c VIDEO_DIR docs/AIO_GUIDE.md`; expected: 2 o más (una por idioma).
- [ ] **Step 3: Commit** `Guías: carpetas en Docker`.

### Task 5: Prueba real

- [ ] **Step 1:** Construir la imagen local y arrancar con una carpeta de videos local; comprobar que se escribe un archivo en `/videos`.
- [ ] **Step 2:** Con un servidor SMB de prueba en un contenedor (usuario y contraseña de prueba generados), comprobar que `/music` se monta, se escribe y conserva acentos.
- [ ] **Step 3:** El dueño arranca con `\\Servidor\server\Music` y `K:\`, escribiendo él su contraseña. Medir cuánto tarda el índice de la biblioteca.
- [ ] **Step 4:** Solo con su permiso: push, PR, CI y release.
