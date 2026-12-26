#!/bin/sh
# Baut die WD-App:  sh build-nas.sh  ->  dist/Gezeiten_<Version>_EX2Ultra.bin
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
T=${TMPDIR:-/tmp}/wdpksrc
[ -x "$T/mksapkg-OS5" ] || git clone -q --depth 1 https://github.com/WDCommunity/wdpksrc.git "$T"
chmod +x "$T/mksapkg-OS5"
C=$(mktemp); printf 'openssl_conf=i\n[i]\nproviders=p\n[p]\ndefault=d\nlegacy=l\n[d]\nactivate=1\n[l]\nactivate=1\n' > "$C"; export OPENSSL_CONF="$C"
W=$(mktemp -d); A="$W/Gezeiten"
mkdir -p "$A/web/static" "$A/wheels" "$HERE/dist"
cp "$HERE"/nas/Gezeiten/* "$A/"
cp "$HERE"/web/*.py "$HERE/web/schema.json" "$A/web/"
cp "$HERE"/web/static/* "$A/web/static/"
pip download -q --no-deps --only-binary=:all: --python-version 3.9.2 --implementation cp --abi cp39 --abi abi3 --abi none \
  --platform manylinux2014_armv7l --platform manylinux_2_17_armv7l --platform manylinux_2_28_armv7l --platform manylinux_2_31_armv7l --platform linux_armv7l \
  -d "$A/wheels" -r "$HERE/nas/Gezeiten/requirements-arm.txt"
chmod +x "$A"/*.sh
VER=$(sed -n 's/^Version:[[:space:]]*//p' "$A/apkg.rc")
(cd "$A" && "$T/mksapkg-OS5" -E -s -m MyCloudEX2Ultra >/dev/null)
mv "$W"/MyCloudEX2Ultra_Gezeiten_* "$HERE/dist/Gezeiten_${VER}_EX2Ultra.bin"
rm -rf "$W" "$C"
ls -l "$HERE/dist"
