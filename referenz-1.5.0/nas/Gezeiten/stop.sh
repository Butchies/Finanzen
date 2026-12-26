#!/bin/sh
. "$(cd "$(dirname "$0")" && pwd)/env.sh"
docker stop $NAME >/dev/null 2>&1
exit 0
