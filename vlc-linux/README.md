# Personal VLC Build — Linux

A customized, personally-built **VLC 3.0.24** for Linux with a redesigned
**Open Network Stream** dialog and tuned streaming/audio defaults — built so
future customizations slot in easily.

## Where the source comes from (and what this does NOT do)

The VLC source is copied **read-only** from the public GPL-2.0 project at
`github.com/videolan/vlc` (tag `3.0.24`) into `vlc-src/` at the repository
root. Cloning/downloading public source:

- **cannot** create commits, pull requests, issues or any change on the
  upstream VideoLAN repository — that would require push access, which does
  not exist here;
- does **not** create a public fork — the copy stays private in this
  workspace (`vlc-src/` is gitignored);
- does **not** notify or contact VideoLAN in any way.

All customizations live as patch files in `patches/`, applied on top of the
pristine copy. `vlc-src/` itself is never committed.

## What you get

### 📡 Redesigned Open Network Stream dialog
- protocol helper dropdown (`https://`, `rtsp://`, `rtmp://`, `udp://`, …)
  auto-prepended when the address has no scheme
- **Favorite streams** — save your go-to radio/TV URLs, double-click to load
- **Recent streams** — your last 10 streams, one tap away
- streams also appear in VLC's own *Media → Open Recent Media* menu

### 🎛 Tuned defaults
`config/vlcrc-snippet` — streaming buffers, equalizer, replay gain and more,
ready to merge into `~/.config/vlc/vlcrc`.

## Build it (on your Linux machine)

```bash
cd vlc-linux

# 1. Install build dependencies (apt / dnf / pacman auto-detected)
./install-deps.sh

# 2. Build + install (defaults to ~/.local/vlc-custom)
./build.sh

# 3. Run your personal VLC
~/.local/vlc-custom/bin/vlc
```

- `fetch-vlc.sh` re-copies the source if `vlc-src/` is missing.
- `build.sh` is idempotent: patches are applied only once, so it is safe to
  re-run. Extra `./configure` options can be passed through:
  `./build.sh --disable-nls`.
- The stock VLC from your distro stays untouched — this build lives entirely
  in the install prefix and shares `~/.config/vlc` settings.

First build compiles all of VLC and can take **30–60+ minutes** on a modest
machine; later rebuilds after patch changes are much faster (`make` in
`vlc-src/`).

## Where the custom settings live

| What | Where |
|---|---|
| Favorite streams | `~/.config/vlc/vlc-qt-interface.conf` → `[StreamDialog]` `favorites=...` |
| Recent streams | same file → `[StreamDialog]` `recents=...` |
| Audio/stream defaults | `~/.config/vlc/vlcrc` (see `config/vlcrc-snippet`) |

## Layout

```text
vlc-linux/
├── README.md                     # this file
├── fetch-vlc.sh                  # read-only copy of VLC 3.0.24 source
├── install-deps.sh               # build dependencies (apt/dnf/pacman)
├── build.sh                      # apply patches + configure + make + install
├── config/
│   └── vlcrc-snippet             # tuned defaults to merge into ~/.config/vlc/vlcrc
└── patches/
    └── 0001-network-stream-dialog.patch   # redesigned Open Network Stream dialog
```

## Adding more customizations later

1. Edit the tree in `vlc-src/` (it is a normal git checkout).
2. `git -C vlc-src diff` → save as the next numbered patch in `patches/`.
3. `./build.sh` picks up new patches automatically.

## License

VLC is GPL-2.0-or-later. The patches in `patches/` are derivative works of
the VLC sources and are provided under the same license.
