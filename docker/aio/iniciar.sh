#!/usr/bin/env bash
# elvigilante-aio launcher for Mac and Linux. Double-click (Mac: open it with Terminal) or run ./iniciar.sh
# 1) checks Docker  2) asks for the music folder the first time (.env)  3) gets the latest
# version and starts it  4) opens the page. Accounts are kept: never "down -v".
GUIDE=https://djelvigilante.com/aio

write_env() {  # dir music_dir -> .env with MUSIC_DIR (double quotes, $ doubled for compose)
  local dir=$1 value=${2//\$/\$\$} env=$1/.env
  value=${value//\"/\\\"}
  if [ -f "$env" ]; then grep -v '^[[:space:]]*MUSIC_DIR[[:space:]]*=' "$env" > "$env.tmp" || true; else : > "$env.tmp"; fi
  printf 'MUSIC_DIR="%s"\n' "$value" >> "$env.tmp" && mv "$env.tmp" "$env"
}

env_value() {  # dir name
  [ -f "$1/.env" ] || return 0
  sed -n "s/^[[:space:]]*$2[[:space:]]*=[[:space:]]*//p" "$1/.env" | tail -1 | sed "s/[[:space:]]*$//; s/^[\"']//; s/[\"']$//"
}

set_env() {  # dir name value: single quotes, so compose takes it as typed. Empty value: the line goes.
  local env=$1/.env value=${3//\'/\\\'}
  local -; umask 077   # .env holds the share password: only its owner reads it
  rm -f "$env.tmp"
  if [ -f "$env" ]; then grep -v "^[[:space:]]*$2[[:space:]]*=" "$env" > "$env.tmp" || true; else : > "$env.tmp"; fi
  [ -n "$3" ] && printf "%s='%s'\n" "$2" "$value" >> "$env.tmp"
  mv "$env.tmp" "$env"
}

mount_list() { mount; }

to_share() {  # //server/share/folder, smb://..., or a share mounted on the Mac -> "server" and "share/folder"
  local p=${1%/} src target
  case $p in
    smb://*) p=//${p#smb://} ;;
    //*) ;;
    *) while read -r src _ target _; do
         case $p/ in "$target"/*) p=$src${p#"$target"}; break ;; esac
       done < <(mount_list | grep '(smbfs')
       case $p in //*) ;; *) return 0 ;; esac ;;
  esac
  p=${p#//}; local host=${p%%/*} path=${p#*/}
  host=${host##*@}
  [ "$path" != "$p" ] && printf '%s\n%s' "$host" "$path"
}

smb_text_ok() { case $1 in *,*) return 1 ;; esac; }   # a comma ends a mount option

stop_with() { printf '\n%s\nGuia / Guide: %s\n' "$1" "$GUIDE"; exit "$2"; }

pick_folder() {
  local title=${1:-Elige la carpeta de tu musica / Choose your music folder}
  if [ "$(uname)" = Darwin ]; then
    osascript -e "POSIX path of (choose folder with prompt \"$title\")" 2>/dev/null
  elif command -v zenity >/dev/null; then
    zenity --file-selection --directory --title "$title" 2>/dev/null
  else
    read -r -p "$title: " f && printf '%s' "$f"
  fi
}

ask_folders() {  # dir. First time only; MUSIC_DIR is written last, so a half-done answer is asked again
  local dir=$1 n folder share host path user password videos lyrics
  for n in MUSIC_DIR VIDEO_DIR LYRICS_DIR COMPOSE_FILE COMPOSE_PATH_SEPARATOR SMB_HOST SMB_ADDR SMB_PATH SMB_USER SMB_PASSWORD; do
    [ -f "$dir/.env" ] && set_env "$dir" "$n" ''
  done
  echo 'Elige la carpeta de tu musica... / Choose your music folder...'
  echo '(carpeta de red / network folder: //servidor/carpeta)'
  read -r -p 'Carpeta de red, o Enter para elegir una de este equipo / Network folder, or Enter to pick a local one: ' folder
  [ -n "$folder" ] || folder=$(pick_folder)
  folder=${folder%/}
  share=$(to_share "$folder")
  if [ -n "$share" ]; then
    host=${share%%$'\n'*}; path=${share#*$'\n'}
    read -r -p 'Usuario de esa carpeta / User name for that folder: ' user
    read -r -s -p 'Contrasena (no se ve) / Password (hidden): ' password; echo
    smb_text_ok "$user" && smb_text_ok "$password" && smb_text_ok "$path" || stop_with "Docker no admite comas en el usuario, la contrasena ni la carpeta de red.
Docker cannot take commas in the network user, password or folder." 4
  else
    [ -n "$folder" ] && [ -d "$folder" ] || stop_with 'No elegiste carpeta. / No folder chosen.' 4
  fi
  read -r -p 'Otra carpeta para los videos? (s/N) / A separate folder for videos? (y/N) ' videos
  case $videos in
    [sSyY]*)
      videos=$(pick_folder 'Elige la carpeta de tus videos / Choose your videos folder'); videos=${videos%/}
      if [ -n "$videos" ] && [ -d "$videos" ] && [ -z "$(to_share "$videos")" ]; then set_env "$dir" VIDEO_DIR "$videos"
      else echo 'Los videos van con la musica. / Videos go with the music.'; fi ;;
  esac
  read -r -p 'Guardar las letras en su propia carpeta? (s/N) / Save lyrics in their own folder? (y/N) ' lyrics
  case $lyrics in
    [sSyY]*)
      lyrics=$(pick_folder 'Elige la carpeta de las letras / Choose your lyrics folder'); lyrics=${lyrics%/}
      if [ -n "$lyrics" ] && [ -d "$lyrics" ] && [ -z "$(to_share "$lyrics")" ]; then set_env "$dir" LYRICS_DIR "$lyrics"
      else echo 'Sin letras. / No lyrics.'; fi ;;
  esac
  if [ -n "$share" ]; then
    set_env "$dir" SMB_HOST "$host"; set_env "$dir" SMB_PATH "$path"
    set_env "$dir" SMB_USER "$user"; set_env "$dir" SMB_PASSWORD "$password"
    set_env "$dir" COMPOSE_PATH_SEPARATOR ,; set_env "$dir" COMPOSE_FILE compose.yaml,compose.red.yaml
    folder=./local-unused
  fi
  write_env "$dir" "$folder"
}

[ -n "${AIO_LAUNCHER_LIB:-}" ] && return 0   # tests load only the functions above

here=$(cd "$(dirname "$0")" && pwd); cd "$here" || exit 1
echo 'El Vigilante - Descargas'
command -v docker >/dev/null || stop_with "No encuentro Docker. Instala Docker Desktop y vuelve a abrir iniciar.sh.
Docker is not installed. Install Docker Desktop and open iniciar.sh again." 2
if ! docker info >/dev/null 2>&1; then
  if [ "$(uname)" = Darwin ]; then echo 'Abriendo Docker Desktop... / Starting Docker Desktop...'; open -a Docker || true; fi
  for _ in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 3; done
  docker info >/dev/null 2>&1 || stop_with "Docker Desktop no esta funcionando. Abrelo y espera a que diga 'Running'.
Docker Desktop is not running. Open it and wait for 'Running'." 3
fi

[ -n "$(env_value "$here" MUSIC_DIR)" ] || ask_folders "$here"
server=$(env_value "$here" SMB_HOST)
if [ -n "$server" ]; then
  # Docker's Linux may not know the computer's name: give it the number when this system can tell it.
  addr=$(getent ahostsv4 "$server" 2>/dev/null | awk '{print $1; exit}')
  [ -n "$addr" ] || addr=$(dscacheutil -q host -a name "$server" 2>/dev/null | awk '/^ip_address:/{print $2; exit}')
  set_env "$here" SMB_ADDR "${addr:-$server}"
fi

echo 'Buscando la version nueva... / Checking for a new version...'
docker compose pull || echo '(sin conexion: uso la version que ya tienes / offline: using the version you have)'
# -y: if the network folder's password or address changed, connect again; if not, nothing restarts.
docker compose up -d ${server:+-y} || stop_with "No se pudo arrancar. / Could not start.${server:+
Revisa que $server este encendido y el usuario y la contrasena (borra la linea MUSIC_DIR de .env para que pregunte otra vez).
Check that $server is on, and the user and password (delete the MUSIC_DIR line in .env to be asked again).}" 5

port=$(env_value "$here" AIO_PORT); url="http://localhost:${port:-8765}"
for _ in $(seq 1 45); do
  if curl -sf -H 'Host: localhost' "$url/health" >/dev/null 2>&1; then
    echo "Listo: $url / Ready: $url"
    if [ "$(uname)" = Darwin ]; then open "$url"; else xdg-open "$url" >/dev/null 2>&1 || true; fi
    exit 0
  fi
  sleep 2
done
docker compose logs --tail 30
stop_with 'La pagina no respondio. / The page did not answer.' 6
