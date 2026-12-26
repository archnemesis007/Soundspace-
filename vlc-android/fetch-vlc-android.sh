#!/usr/bin/env bash
# Fetch a read-only copy of the official VLC for Android source (tag 3.7.2).
# Nothing is pushed or published upstream; the copy stays local and is
# excluded from git (see ../.gitignore).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
SRC_DIR="$ROOT_DIR/vlc-android-src"
VLC_ANDROID_TAG="3.7.2"
VLC_ANDROID_REPO="https://github.com/videolan/vlc-android.git"

if [ -d "$SRC_DIR/.git" ]; then
    echo "vlc-android-src already present:"
    git -C "$SRC_DIR" log --oneline -1
    exit 0
fi

rm -rf "$SRC_DIR"
echo "Cloning VLC for Android $VLC_ANDROID_TAG (shallow)..."
git clone --depth 1 --branch "$VLC_ANDROID_TAG" "$VLC_ANDROID_REPO" "$SRC_DIR"
echo "Done:"
git -C "$SRC_DIR" log --oneline -1
