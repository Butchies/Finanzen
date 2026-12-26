#!/bin/sh
set -eu
command -v docker >/dev/null || { echo "Docker auf dem NAS aktivieren"; exit 1; }
mkdir -p "$2"
cp -R "$1/." "$2/"
