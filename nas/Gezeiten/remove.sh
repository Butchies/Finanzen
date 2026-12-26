#!/bin/sh
. "${1:?}/env.sh"
set -eu
for c in gezeiten-https gezeiten-server; do
 if docker inspect "$c" >/dev/null 2>&1; then docker rm -f "$c"; fi
done
case "$1" in */Nas_Prog/Gezeiten) rm -rf "$1";; *) exit 1;; esac
