#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_JAR:?Pfad zur platform android.jar}" "${BUILD_TOOLS:?Android Build Tools 35}" "${KEYSTORE:?Privater Signaturschlüssel}" "${KEY_PASS_FILE:?Private Passwortdatei}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work"/{classes,dex,assets/assets} ../../downloads
cp ../../web/static/index.html "$work/assets/"
cp ../../web/static/*.{js,css} "$work/assets/assets/"
if [[ -n "${ECJ_JAR:-}" ]]; then
 java -jar "$ECJ_JAR" -1.8 -nowarn -proc:none -cp "$ANDROID_JAR" -d "$work/classes" Main.java
else
 javac -source 8 -target 8 -cp "$ANDROID_JAR" -d "$work/classes" Main.java
fi
(cd "$work/classes"; zip -qr "$work/classes.zip" .)
"$BUILD_TOOLS/d8" --min-api 30 --lib "$ANDROID_JAR" --output "$work/dex" "$work/classes.zip"
"$BUILD_TOOLS/aapt" package -f -M AndroidManifest.xml -S res -A "$work/assets" -I "$ANDROID_JAR" -F "$work/base.apk"
(cd "$work/dex"; zip -q "$work/base.apk" classes.dex)
"$BUILD_TOOLS/zipalign" -f 4 "$work/base.apk" "$work/aligned.apk"
"$BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-pass "file:$KEY_PASS_FILE" --out ../../downloads/Gezeiten-Android.apk "$work/aligned.apk"
"$BUILD_TOOLS/apksigner" verify --verbose ../../downloads/Gezeiten-Android.apk
