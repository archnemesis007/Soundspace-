#!/usr/bin/env bash
#
# fetch-vlc.sh - Copy the VLC source tree for the personal Linux build.
#
# This is a READ-ONLY copy of the public GPL-2.0 source published at
# github.com/videolan/vlc. Cloning does not and cannot modify, commit to,
# or notify the upstream VideoLAN repository. No fork is created, nothing
# is pushed anywhere, and the copy stays private in this workspace.
#
set -euo pipefail

VLC_TAG="3.0.24"                       # latest stable release line
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="$REPO_DIR/vlc-src"

if [ -d "$SRC_DIR/.git" ]; then
    echo "VLC source already present at: $SRC_DIR"
    echo "Current revision: $(git -C "$SRC_DIR" describe --tags --always)"
    exit 0
fi

echo "Copying VLC $VLC_TAG source (shallow, read-only)..."
git clone --depth 1 --branch "$VLC_TAG" \
    https://github.com/videolan/vlc.git "$SRC_DIR"

echo "Done. Source tree: $SRC_DIR"
