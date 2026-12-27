#!/bin/sh
# Abre la pagina a tu red local (un NAS) con contrasena. / Open the page to your local
# network (a NAS) with a password.      sh red.sh 192.168.1.50
# Para cerrarla / to close it:          sh red.sh off
set -eu
cd "$(dirname "$0")"
PATH="$PATH:/usr/local/bin"
ip="${1:-}"
[ -n "$ip" ] || { echo "Uso / Usage: sh red.sh <IP de este equipo / this machine> | off"; exit 1; }
pw=''
if [ "$ip" != off ]; then
    trap 'stty echo 2>/dev/null || true' EXIT INT
    stty -echo 2>/dev/null || true
    printf 'Contrasena nueva (8 o mas) / New password (8 or more): '; read -r pw; echo
    printf 'Repitela / Repeat it: '; read -r again; echo
    stty echo 2>/dev/null || true
    [ "$pw" = "$again" ] || { echo "No coinciden. / They do not match."; exit 1; }
    [ "${#pw}" -ge 8 ] || { echo "Muy corta. / Too short."; exit 1; }
    case "$pw" in *"'"*) echo "Sin comillas simples. / No single quotes."; exit 1;; esac
fi
umask 077
touch .env
{
    grep -v -e '^AIO_BIND=' -e '^AIO_PASSWORD=' .env || true
    if [ -n "$pw" ]; then printf "AIO_BIND=%s\nAIO_PASSWORD='%s'\n" "$ip" "$pw"; fi
} > .env.new
mv .env.new .env
docker compose create
echo "Guardado. Para arrancar / Saved. To start:  docker compose up -d"
