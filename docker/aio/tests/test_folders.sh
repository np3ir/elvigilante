#!/usr/bin/env bash
# What compose builds from .env: videos folder and a music folder on the network. Needs no image.
set -u
here=$(cd "$(dirname "$0")/.." && pwd); fail=0
ok() { echo "ok   $1"; }; bad() { echo "FAIL $1"; fail=1; }
PY=$(command -v python3 >/dev/null 2>&1 && python3 -c '' 2>/dev/null && echo python3 || echo python)
tmp=$(mktemp -d); cp "$here"/compose*.yaml "$tmp/"; cd "$tmp" || exit 1
check() {  # name, python expression over c (the compose config)
  docker compose config --format json 2>err.txt \
    | PYTHONIOENCODING=utf-8 $PY -c 'import json,sys
c=json.load(sys.stdin); s=c["services"]["aio"]; v={x["target"]: x for x in s["volumes"]}; e=s.get("environment") or {}
sys.exit(0 if eval(sys.argv[1]) else 1)' "$2" && ok "$1" || { bad "$1"; cat err.txt; }
}
printf 'MUSIC_DIR="D:/Music"\n' > .env
check "no videos folder: videos stay in the music one" \
  'v["/videos"]["source"] == v["/music"]["source"] and not e["AIO_VIDEO_DIR"]'
printf 'MUSIC_DIR="D:/Music"\nVIDEO_DIR="E:/VIDEOS MUSICALES"\n' > .env
check "own videos folder" 'v["/videos"]["source"].endswith("VIDEOS MUSICALES") and e["AIO_VIDEO_DIR"]'
check "no lyrics folder: lyrics are off" 'not e["AIO_LYRICS_DIR"]'
printf 'MUSIC_DIR="D:/Music"\nLYRICS_DIR="E:/Letras"\n' > .env
check "own lyrics folder" 'v["/lyrics"]["source"].endswith("Letras") and e["AIO_LYRICS_DIR"]'
cat > .env <<'END'
MUSIC_DIR="./local-unused"
COMPOSE_PATH_SEPARATOR=,
COMPOSE_FILE=compose.yaml,compose.red.yaml
SMB_ADDR='192.168.1.10'
SMB_PATH='server/Music'
SMB_USER='dj'
SMB_PASSWORD='p$ a\'b'
END
check "music on the network replaces the local mount" \
  'v["/music"]["type"] == "volume" and v["/music"]["source"] == "music_share"'
check "cifs volume with the share and the password as typed" \
  'c["volumes"]["music_share"]["driver_opts"]["type"] == "cifs" and c["volumes"]["music_share"]["driver_opts"]["device"] == "//192.168.1.10/server/Music" and "password=p$$ a\x27b," in c["volumes"]["music_share"]["driver_opts"]["o"]'
cd /; rm -rf "$tmp"; exit $fail
