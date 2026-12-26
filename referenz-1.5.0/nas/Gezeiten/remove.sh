#!/bin/sh
# Entfernt nur das Programm. Die Finanzdaten (Volume gezeiten-data) bleiben erhalten.
. "$(cd "$(dirname "$0")" && pwd)/env.sh"
docker rm -f $NAME >/dev/null 2>&1
case "${1:-}" in */Nas_Prog/Gezeiten) rm -rf "$1";; esac
exit 0
