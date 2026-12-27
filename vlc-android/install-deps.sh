#!/usr/bin/env bash
# Installs the prerequisites for the private VLC for Android build:
# JDK 17 and the Android SDK pieces this project needs
# (platform android-36, build-tools 36.0.0, platform-tools).
# Safe to re-run.
set -euo pipefail

echo "==> Java (JDK 17)"
if command -v java >/dev/null 2>&1 && java -version 2>&1 | head -n 1 | grep -q '"17'; then
    echo "found: $(java -version 2>&1 | head -n 1)"
elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y openjdk-17-jdk
else
    echo "JDK 17 not found. Install it from https://adoptium.net/ (or your distro,"
    echo "e.g. Fedora: sudo dnf install java-17-openjdk-devel) and re-run this script."
    exit 1
fi

echo "==> Android SDK"
SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
SDKMANAGER=""
for cand in "$SDK_DIR/cmdline-tools/latest/bin/sdkmanager" "$SDK_DIR/tools/bin/sdkmanager"; do
    if [ -x "$cand" ]; then
        SDKMANAGER="$cand"
        break
    fi
done
if [ -z "$SDKMANAGER" ] && command -v sdkmanager >/dev/null 2>&1; then
    SDKMANAGER="$(command -v sdkmanager)"
fi

if [ -z "$SDKMANAGER" ]; then
    cat <<EOF
sdkmanager not found. Either:
  - Install Android Studio from https://developer.android.com/studio
    (it bundles the SDK and sdkmanager), or
  - Download the "Command line tools only" package from developer.android.com,
    unzip it to $SDK_DIR/cmdline-tools/latest/
Then re-run this script.
EOF
    exit 1
fi

echo "using: $SDKMANAGER"
yes | "$SDKMANAGER" --sdk_root="$SDK_DIR" --licenses >/dev/null 2>&1 || true
"$SDKMANAGER" --sdk_root="$SDK_DIR" "platforms;android-36" "build-tools;36.0.0" "platform-tools"

echo
echo "done. SDK at $SDK_DIR"
echo "if it is not your default SDK location, export ANDROID_HOME=$SDK_DIR"
