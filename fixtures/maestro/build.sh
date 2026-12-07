#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sdk="${ANDROID_HOME:?Android SDK required}"
tools="$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)"
for tool in d8 aapt zipalign apksigner; do test -x "$tools/$tool"; done
jar="$sdk/platforms/android-30/android.jar"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/classes" "$work/dex"
javac -source 8 -target 8 -classpath "$jar" -d "$work/classes" "$here/MainActivity.java"
"$tools/d8" --min-api 23 --lib "$jar" --output "$work/dex" "$work/classes/dev/uiinspector/fixture/MainActivity.class"
"$tools/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -F "$work/unsigned.apk"
(cd "$work/dex" && "$tools/aapt" add "$work/unsigned.apk" classes.dex)
"$tools/zipalign" -f 4 "$work/unsigned.apk" "$work/aligned.apk"
keytool -genkeypair -keystore "$work/debug.jks" -storepass android -keypass android -alias debug -keyalg RSA -keysize 2048 -validity 365 -dname "CN=UI Inspector fixture"
"$tools/apksigner" sign --ks "$work/debug.jks" --ks-pass pass:android --key-pass pass:android --out "$work/fixture.apk" "$work/aligned.apk"
adb install -r "$work/fixture.apk"
