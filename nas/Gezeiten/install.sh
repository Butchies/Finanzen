#!/bin/sh
# WD ruft auf: install.sh <entpacktes Paket> <Nas_Prog>
set -eu
SRC="${1:?}"; DST="${2:?}/Gezeiten"
mkdir -p "$DST"
[ "$(cd "$SRC" && pwd -P)" = "$(cd "$DST" && pwd -P)" ] || cp -R "$SRC/." "$DST/"
