#!/bin/sh
# Im Hintergrund, damit das WD-Dashboard nicht in eine Zeitüberschreitung läuft
nohup sh "${1:?}/run.sh" "$1" >/dev/null 2>&1 &
