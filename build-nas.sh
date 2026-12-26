#!/bin/sh
set -eu
ROOT=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
A="$WORK/Gezeiten"
mkdir -p "$A/web/static" "$A/wheels"
cp "$ROOT"/nas/Gezeiten/* "$A/"
cp "$ROOT"/web/*.py "$ROOT/web/schema.json" "$A/web/"
cp "$ROOT"/web/static/* "$A/web/static/"
chmod +x "$A"/*.sh
python3 -m pip download --only-binary=:all: --no-deps --python-version 3.9.2 --implementation cp --abi cp39 --abi abi3 --abi none \
 --platform manylinux2014_armv7l --platform manylinux_2_17_armv7l --platform manylinux_2_28_armv7l --platform manylinux_2_31_armv7l --platform linux_armv7l \
 -d "$A/wheels" -r "$A/requirements-arm.txt"
if [ -z "${MKSAPKG:-}" ]; then
 git clone --depth 1 https://github.com/WDCommunity/wdpksrc.git "$WORK/wdpksrc"
 MKSAPKG="$WORK/wdpksrc/mksapkg-OS5"
fi
chmod +x "$MKSAPKG"
printf 'openssl_conf=i\n[i]\nproviders=p\n[p]\ndefault=d\nlegacy=l\n[d]\nactivate=1\n[l]\nactivate=1\n' > "$WORK/openssl.conf"
(cd "$A" && OPENSSL_CONF="$WORK/openssl.conf" "$MKSAPKG" -E -s -m MyCloudEX2Ultra)
cp "$WORK"/MyCloudEX2Ultra_Gezeiten_* "$ROOT/downloads/Gezeiten-MyCloudEX2Ultra-OS5.bin"
(cd "$ROOT/downloads" && sha256sum Gezeiten-Android.apk Gezeiten-Windows.exe Gezeiten-MyCloudEX2Ultra-OS5.bin Gezeiten-Server.zip > SHA256SUMS)
