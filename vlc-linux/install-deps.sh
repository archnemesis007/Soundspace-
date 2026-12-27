#!/usr/bin/env bash
#
# install-deps.sh - Install everything needed to build the personal VLC
# on a Linux machine. Supports apt (Debian/Ubuntu), dnf (Fedora) and
# pacman (Arch) based distros.
#
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    SUDO="sudo"
else
    SUDO=""
fi

TOOLCHAIN_COMMON="git autoconf automake libtool gettext pkg-config flex bison yasm nasm cmake"

APT_PKGS="$TOOLCHAIN_COMMON build-essential
 libavcodec-dev libavformat-dev libavutil-dev libswscale-dev
 libmpeg2-4-dev libmad0-dev liba52-0.7.4-dev libmpcdec-dev
 libogg-dev libvorbis-dev libflac-dev libopus-dev libtheora-dev
 libx264-dev libx265-dev libvpx-dev libopenjp2-7-dev libdav1d-dev
 libdvdnav-dev libdvdread-dev libbluray-dev
 libpulse-dev libasound2-dev libjack-jackd2-dev
 qtbase5-dev qtbase5-dev-tools qttools5-dev qttools5-dev-tools libqt5svg5-dev
 libfreetype6-dev libfontconfig1-dev libfribidi-dev libharfbuzz-dev
 libx11-dev libxext-dev libxinerama-dev libxpm-dev
 libxcb1-dev libxcb-keysyms1-dev libxcb-shm0-dev libxcb-xv0-dev
 libxcb-randr0-dev libxcb-xkb-dev
 libdbus-1-dev libgnutls28-dev libarchive-dev libnotify-dev libsecret-1-dev
 libnfs-dev libupnp-dev libssh2-1-dev libprotobuf-dev protobuf-compiler
 libmicrodns-dev liblua5.2-dev"

DNF_PKGS="$TOOLCHAIN_COMMON gcc-c++
 ffmpeg-devel libmpeg2-devel libmad-devel a52dec-devel
 libogg-devel libvorbis-devel flac-devel opus-devel libtheora-devel
 x264-devel x265-devel libvpx-devel dav1d-devel
 dvdnav-devel libbluray-devel
 pulseaudio-libs-devel alsa-lib-devel jack-audio-connection-kit-devel
 qt5-qtbase-devel qt5-qttools-devel qt5-qtsvg-devel
 freetype-devel fontconfig-devel fribidi-devel harfbuzz-devel
 libX11-devel libXext-devel libxcb-devel libxkbcommon-x11-devel
 dbus-devel gnutls-devel libarchive-devel libnotify-devel libsecret-devel
 libnfs-devel libupnp-devel libssh2-devel protobuf-devel lua-devel"

PACMAN_PKGS="base-devel $TOOLCHAIN_COMMON
 ffmpeg libmpeg2 libmad a52dec libogg libvorbis flac opus libtheora
 x264 x265 libvpx dav1d
 libdvdnav libdvdread libbluray
 alsa-lib libpulse jack2
 qt5-base qt5-tools qt5-svg
 freetype2 fontconfig fribidi harfbuzz
 libx11 libxext libxcb libxkbcommon-x11
 dbus gnutls libarchive libnotify libsecret libnfs libupnp libssh2
 protobuf lua52"

if command -v apt-get >/dev/null 2>&1; then
    echo "==> Detected apt-based system"
    $SUDO apt-get update
    # Best shortcut: pull the full dependency list of the distro's VLC package
    if $SUDO apt-get build-dep -y vlc; then
        echo "==> Installed VLC build dependencies via 'apt-get build-dep vlc'"
    else
        echo "==> Falling back to explicit package list"
        $SUDO apt-get install -y $APT_PKGS
    fi
elif command -v dnf >/dev/null 2>&1; then
    echo "==> Detected dnf-based system"
    if $SUDO dnf builddep -y vlc; then
        echo "==> Installed VLC build dependencies via 'dnf builddep vlc'"
    else
        $SUDO dnf install -y $DNF_PKGS
    fi
elif command -v pacman >/dev/null 2>&1; then
    echo "==> Detected pacman-based system"
    $SUDO pacman -S --needed --noconfirm $PACMAN_PKGS
else
    echo "ERROR: no supported package manager found (apt/dnf/pacman)." >&2
    echo "Install the VLC build dependencies manually, then run build.sh." >&2
    exit 1
fi

echo
echo "All done. Next: ./build.sh"
