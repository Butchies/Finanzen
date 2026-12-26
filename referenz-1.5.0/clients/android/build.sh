#!/bin/sh
# Baut dist/Gezeiten-Android.apk (Debian/Ubuntu: aapt apksigner zipalign dalvik-exchange android-sdk-platform-23)
# Signaturschlüssel: KEYSTORE / KEYPASS (bleibt außerhalb des Projekts)
set -e
H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
mkdir -p "$W/classes" "$H/../../dist"
aapt package -f -M "$H/AndroidManifest.xml" -S "$H/res" -I "$JAR" -F "$W/u.apk"
javac -nowarn --release 8 -cp "$JAR" -d "$W/classes" "$H/Main.java"
dalvik-exchange --dex --min-sdk-version=24 --output="$W/classes.dex" "$W/classes"
(cd "$W" && aapt add u.apk classes.dex >/dev/null)
zipalign -f 4 "$W/u.apk" "$W/a.apk"
apksigner sign --ks "${KEYSTORE:?}" --ks-pass "env:KEYPASS" --out "$H/../../dist/Gezeiten-Android.apk" "$W/a.apk"
rm -rf "$W"
