#!/bin/sh
# Baut dist/Gezeiten-Einrichtung.exe (mono: mcs)
set -e
H=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d)
mkdir -p "$W/web/static" "$W/wheels" "$H/dist"
cp "$H"/nas/Gezeiten/* "$W/"; cp "$H"/web/*.py "$H/web/schema.json" "$W/web/"; cp "$H"/web/static/* "$W/web/static/"
pip download -q --no-deps --only-binary=:all: --python-version 3.9.2 --implementation cp --abi cp39 --abi abi3 --abi none \
  --platform manylinux2014_armv7l --platform manylinux_2_17_armv7l --platform manylinux_2_28_armv7l --platform manylinux_2_31_armv7l --platform linux_armv7l \
  -d "$W/wheels" -r "$H/nas/Gezeiten/requirements-arm.txt"
tar -czf "$W.tar.gz" --owner=0 --group=0 -C "$W" .
mcs -nologo -langversion:5 -target:winexe -codepage:utf8 -r:System.Windows.Forms.dll -r:System.Drawing.dll \
  -resource:"$W.tar.gz",app.tar.gz -out:"$H/dist/Gezeiten-Einrichtung.exe" "$H/windows/Einrichtung.cs"
rm -rf "$W" "$W.tar.gz"
