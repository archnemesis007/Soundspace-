#!/usr/bin/env bash
#
# build.sh - Apply the custom patches and build the personal VLC.
#
# Usage:
#   ./build.sh [extra ./configure options...]
#
# Environment:
#   PREFIX   install location (default: $HOME/.local/vlc-custom)
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
SRC_DIR="$REPO_DIR/vlc-src"
PREFIX="${PREFIX:-$HOME/.local/vlc-custom}"

# 1. Make sure we have the source copy
if [ ! -d "$SRC_DIR/.git" ]; then
    echo "==> VLC source not found, fetching it..."
    "$SCRIPT_DIR/fetch-vlc.sh"
fi

# 2. Apply the personal customizations (idempotent)
apply_patch() {
    local patch="$1"
    if git -C "$SRC_DIR" apply --reverse --check "$patch" >/dev/null 2>&1; then
        echo "==> Already applied: $(basename "$patch")"
    else
        git -C "$SRC_DIR" apply "$patch"
        echo "==> Applied: $(basename "$patch")"
    fi
}

for patch in "$SCRIPT_DIR"/patches/*.patch; do
    apply_patch "$patch"
done

# 3. Configure, build, install
cd "$SRC_DIR"

if [ ! -x ./configure ]; then
    echo "==> Bootstrapping build system..."
    ./bootstrap
fi

echo "==> Configuring (prefix: $PREFIX)..."
./configure --prefix="$PREFIX" "$@"

echo "==> Building with $(nproc) jobs (this can take a while)..."
make -j"$(nproc)"

echo "==> Installing..."
make install

echo
echo "Build complete."
echo "Your personal VLC is at: $PREFIX/bin/vlc"
echo "Run it with: $PREFIX/bin/vlc"
echo
echo "Tip: keep the stock system VLC untouched - this build lives"
echo "entirely in $PREFIX and uses ~/.config/vlc for its settings."
