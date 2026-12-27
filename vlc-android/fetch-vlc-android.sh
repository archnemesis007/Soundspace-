#!/usr/bin/env bash
# Fetch a read-only copy of the official VLC for Android source (tag 3.7.2)
# plus its libvlcjni companion repo, mirroring upstream's compile.sh setup.
# Nothing is pushed or published upstream; the copies stay local and are
# excluded from git (see ../.gitignore).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
SRC_DIR="$ROOT_DIR/vlc-android-src"
VLC_ANDROID_TAG="3.7.2"
VLC_ANDROID_REPO="https://github.com/videolan/vlc-android.git"

# libvlcjni: not part of the vlc-android repo, but settings.gradle includes
# its :libvlc project, so Gradle refuses to configure the build without it.
# Branch + tested commit copied from upstream's buildsystem/compile.sh.
LIBVLCJNI_DIR="$SRC_DIR/libvlcjni"
LIBVLCJNI_BRANCH="libvlcjni-3.x"
LIBVLCJNI_TESTED_HASH="0b8dc65efb203c86a0476bc337ddd99ecf1c0ef6"
LIBVLCJNI_REPO="https://code.videolan.org/videolan/libvlcjni.git"

if [ -d "$SRC_DIR/.git" ]; then
    echo "vlc-android-src already present:"
    git -C "$SRC_DIR" log --oneline -1
else
    rm -rf "$SRC_DIR"
    echo "Cloning VLC for Android $VLC_ANDROID_TAG (shallow)..."
    git clone --depth 1 --branch "$VLC_ANDROID_TAG" "$VLC_ANDROID_REPO" "$SRC_DIR"
fi

if [ ! -d "$LIBVLCJNI_DIR/.git" ]; then
    echo "cloning libvlcjni ($LIBVLCJNI_BRANCH, tested commit)..."
    rm -rf "$LIBVLCJNI_DIR"
    git clone --single-branch --branch "$LIBVLCJNI_BRANCH" "$LIBVLCJNI_REPO" "$LIBVLCJNI_DIR"
    git -C "$LIBVLCJNI_DIR" reset --hard "$LIBVLCJNI_TESTED_HASH"
fi

echo "Done:"
git -C "$SRC_DIR" log --oneline -1
git -C "$LIBVLCJNI_DIR" log --oneline -1
