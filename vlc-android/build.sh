#!/usr/bin/env bash
# Build a private VLC for Android APK with the local patches applied.
# Uses the published libvlc-all/medialibrary-all AARs from Maven, so only
# the app module is compiled (no native build). The first run downloads
# Gradle, the Android Gradle Plugin and the app dependencies.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
SRC_DIR="$ROOT_DIR/vlc-android-src"
PATCH_DIR="$SCRIPT_DIR/patches"
OUT_DIR="$SCRIPT_DIR/out"
GRADLE_VERSION="9.3.1"
GRADLE_SHA256="b266d5ff6b90eada6dc3b20cb090e3731302e553a27c5d3e4df1f0d76beaff06"

if [ ! -d "$SRC_DIR/.git" ]; then
    "$SCRIPT_DIR/fetch-vlc-android.sh"
fi

# --- apply patches idempotently --------------------------------------------
for patch in "$PATCH_DIR"/*.patch; do
    [ -f "$patch" ] || continue
    if git -C "$SRC_DIR" apply --reverse --check "$patch" 2>/dev/null; then
        echo "already applied: $(basename "$patch")"
    elif git -C "$SRC_DIR" apply --check "$patch" 2>/dev/null; then
        git -C "$SRC_DIR" apply "$patch"
        echo "applied: $(basename "$patch")"
    else
        echo "error: cannot apply $(basename "$patch") (source tree modified?)" >&2
        exit 1
    fi
done

# --- JDK 17 (required by the Android Gradle Plugin) -------------------------
if ! command -v java >/dev/null 2>&1; then
    echo "error: java not found. Install JDK 17 (see install-deps.sh)." >&2
    exit 1
fi
java_version="$(java -version 2>&1 | head -n 1)"
case "$java_version" in
    *'"17'*) ;;
    *) echo "warning: expected JDK 17, found: $java_version" ;;
esac

# --- Android SDK -------------------------------------------------------------
SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -z "$SDK_DIR" ] && [ -f "$SRC_DIR/local.properties" ]; then
    SDK_DIR="$(grep '^sdk.dir=' "$SRC_DIR/local.properties" | cut -d= -f2- | tr -d '\r')"
fi
if [ -z "$SDK_DIR" ] && [ -d "$HOME/Android/Sdk" ]; then
    SDK_DIR="$HOME/Android/Sdk"
fi
if [ -z "$SDK_DIR" ] || [ ! -d "$SDK_DIR" ]; then
    echo "error: Android SDK not found. Install it (see install-deps.sh) or set ANDROID_HOME." >&2
    exit 1
fi
if [ ! -f "$SRC_DIR/local.properties" ]; then
    printf 'sdk.dir=%s\n' "$SDK_DIR" > "$SRC_DIR/local.properties"
    echo "wrote $SRC_DIR/local.properties (sdk.dir=$SDK_DIR)"
fi

# --- Gradle: wrapper, then a new-enough PATH gradle, then upstream's pin ----
GRADLE_BIN=""
if [ -x "$SRC_DIR/gradlew" ]; then
    GRADLE_BIN="$SRC_DIR/gradlew"
elif command -v gradle >/dev/null 2>&1; then
    gradle_version="$(gradle --version 2>/dev/null | grep -m1 '^Gradle ' | awk '{print $2}')"
    if [ -n "$gradle_version" ] && [ "$(printf '%s' "$gradle_version" | cut -d. -f1)" -ge 9 ]; then
        GRADLE_BIN="gradle"
    else
        echo "gradle on PATH is ${gradle_version:-unknown} (< 9 needed by this build); using pinned Gradle $GRADLE_VERSION instead"
    fi
fi
if [ -z "$GRADLE_BIN" ]; then
    DIST_DIR="$SRC_DIR/.gradle-dist"
    GRADLE_HOME="$DIST_DIR/gradle-$GRADLE_VERSION"
    if [ ! -x "$GRADLE_HOME/bin/gradle" ]; then
        mkdir -p "$DIST_DIR"
        ZIP="$DIST_DIR/gradle-$GRADLE_VERSION-bin.zip"
        echo "downloading Gradle $GRADLE_VERSION..."
        if command -v wget >/dev/null 2>&1; then
            wget -q -O "$ZIP" "https://services.gradle.org/distributions/gradle-$GRADLE_VERSION-bin.zip"
        else
            curl -fsSL -o "$ZIP" "https://services.gradle.org/distributions/gradle-$GRADLE_VERSION-bin.zip"
        fi
        if command -v sha256sum >/dev/null 2>&1; then
            echo "$GRADLE_SHA256  $ZIP" | sha256sum -c - >/dev/null
        else
            echo "$GRADLE_SHA256  $ZIP" | shasum -a 256 -c >/dev/null
        fi
        unzip -q -o "$ZIP" -d "$DIST_DIR"
        rm -f "$ZIP"
    fi
    GRADLE_BIN="$GRADLE_HOME/bin/gradle"
fi

# --- build type: debug (default) or signedRelease (needs a keystore) -------
BUILD_TYPE="${BUILD_TYPE:-debug}"
GRADLE_PROPS=()
if [ "$BUILD_TYPE" = "signedRelease" ]; then
    if [ -z "${KEYSTORE_FILE:-}" ]; then
        echo "error: signedRelease needs KEYSTORE_FILE pointing to your release keystore." >&2
        echo "see the 'Signed release' section in vlc-android/README.md" >&2
        exit 1
    fi
    KEYSTORE_PASSWORD="${KEYSTORE_PASSWORD:-${PASSWORD_KEYSTORE:-}}"
    if [ -z "$KEYSTORE_PASSWORD" ]; then
        echo "error: signedRelease needs KEYSTORE_PASSWORD (or PASSWORD_KEYSTORE)." >&2
        exit 1
    fi
    GRADLE_PROPS+=(-PkeyStoreFile="$KEYSTORE_FILE" -Pstorealias="${KEY_ALIAS:-androiddebugkey}" -Pstorepwd="$KEYSTORE_PASSWORD")
fi

# --- build --------------------------------------------------------------------
echo "building $BUILD_TYPE APK (app module only, prebuilt libvlc from Maven)..."
BUILD_LOG="$(mktemp)"
if ! "$GRADLE_BIN" -p "$SRC_DIR" ${GRADLE_PROPS[@]+"${GRADLE_PROPS[@]}"} ":application:app:assemble${BUILD_TYPE^}" 2>&1 | tee "$BUILD_LOG"; then
    echo "::error::Gradle build failed. Last lines of the build log:"
    tail -n 40 "$BUILD_LOG" | sed -e 's/%/%25/g' -e 's/\r/%0D/g' | while IFS= read -r line; do
        printf '::error::%s\n' "$line"
    done
    exit 1
fi

APK_SRC="$SRC_DIR/application/app/build/outputs/apk/$BUILD_TYPE"
mkdir -p "$OUT_DIR"
cp -f "$APK_SRC"/*.apk "$OUT_DIR"/ 2>/dev/null || true
echo
echo "APK built:"
ls -1 "$APK_SRC"/*.apk
echo "copied to: $OUT_DIR"
if [ "$BUILD_TYPE" = "signedRelease" ]; then
    echo "split APKs (one per CPU architecture): install the arm64-v8a one on your phone,"
    echo "e.g. adb install -r $APK_SRC/*arm64-v8a*.apk"
else
    echo "install with: adb install -r $(ls "$APK_SRC"/*.apk | head -n 1)"
fi
echo "or copy the APK to your phone and open it."
