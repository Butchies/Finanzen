#!/bin/sh
. "${1:?}/env.sh"
for c in gezeiten-https gezeiten-server; do
 if docker inspect "$c" >/dev/null 2>&1; then docker stop "$c" || exit 1; fi
done
