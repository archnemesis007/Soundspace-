# Private VLC for Android build

A personal build of VLC for Android — a read-only copy of
`github.com/videolan/vlc-android` at tag **3.7.2** — with a redesigned
stream panel and a save-to-downloads option in the player.

Provenance:

- The source is fetched by `fetch-vlc-android.sh` into `../vlc-android-src/`
  (git-ignored, never committed here).
- No fork, commit, pull request or issue on the upstream project: this is a
  private copy for personal use, and upstream development is untouched.
- All changes live in `patches/` and are applied locally at build time.

## What's changed

### 1. Stream panel — `patches/0001-network-stream-panel.patch`

The **Streams** screen (open a network stream by URL) gets bigger, clearer
controls:

- **Protocol chips** — one-tap `https://`, `http://`, `rtsp://`, `rtmp://`,
  `udp://`, `sftp://`, `ftp://` chips that insert or replace the scheme of
  the current text.
- **Favorites** — a star button saves the current URL (up to 20, stored
  only on the device). Favorites appear as a chip bar: tap to play,
  long-press to remove.
- **Auto-fix** — a bare host like `example.com/live` is played as
  `https://example.com/live`.
- The history list below the input (already in VLC) serves as recents.

### 2. Save to Downloads — `patches/0002-save-to-downloads.patch`

The player options menu (⋮ while playing) gains **Save to Downloads** for any
playing video or audio:

- **Network streams** (direct HTTP/HTTPS files) are downloaded via the
  Android system `DownloadManager` into `Downloads/Soundspace/`.
- **Files already on the device** (local videos/music) are copied into
  `Downloads/Soundspace/` via MediaStore, so they appear in Files and
  gallery apps too.

Limitation: playlist formats (HLS `.m3u8`, DASH `.mpd`) are not single
files, so the option is hidden for them.

### 3. Always-dark theme — `patches/0004-dark-theme.patch`

VLC defaults to forcing the light theme (`MODE_NIGHT_NO`), so even on a
phone in dark mode the app stayed light. This build forces dark mode
(`MODE_NIGHT_YES`) instead: the app always uses its black night theme.

## Requirements

- A Linux PC (macOS likely works too)
- JDK 17
- Android SDK: platform `android-36`, build-tools `36.0.0`, platform-tools
  (for `adb install`)
- Internet on the first build (Gradle 9.3.1, Android Gradle Plugin,
  libraries, and the prebuilt `libvlc-all` 3.7.7 / `medialibrary-all`
  0.13.24 AARs from Maven)
- A few GB of free disk for Gradle caches and build outputs

No NDK and no native build are needed: the patches are app-level only, and
the engine libraries come as prebuilt AARs — upstream's standard app-only
build. The project builds with compileSdk/targetSdk 36 (Android 16).

## Build

```bash
./install-deps.sh        # once: JDK 17 + Android SDK pieces
./fetch-vlc-android.sh   # clone upstream tag 3.7.2 into ../vlc-android-src
./build.sh               # apply patches, build debug APK into out/
adb install -r out/*.apk
```

The debug APK is signed with the standard debug key and installs as
`org.videolan.vlc.debug`, so it can sit next to the Play Store VLC.

A full from-source build (including compiling libvlc natively) is possible
via upstream's `buildsystem/compile.sh -a arm64-v8a`, but takes hours and
needs the NDK + autotools — not required for these patches.

`build.sh` is idempotent: re-running it detects already-applied patches.

## Build with GitHub Actions (no local SDK needed)

`.github/workflows/build-vlc-android-apk.yml` builds the same debug APK on
GitHub-hosted runners and uploads it as the `vlc-android-apk` artifact.

- Merge this branch into `main` on github.com (one merge). Afterwards it
  runs automatically on pushes to `main` that touch `vlc-android/` and on
  pull requests into `main` — so the APK is downloadable from the PR check
  even before merging. You can also run it manually any time from the
  Actions tab (**Run workflow**).
- Download the artifact from the run page (a zip containing the `.apk`),
  then install it on your phone like any other APK.

## Layout

- `fetch-vlc-android.sh` — clones upstream 3.7.2 into `../vlc-android-src`
- `install-deps.sh` — JDK 17 + Android SDK setup
- `build.sh` — applies patches, runs `:application:app:assembleDebug`
- `patches/0001-network-stream-panel.patch` — Streams screen redesign
- `patches/0002-save-to-downloads.patch` — player "Save to Downloads"
- `patches/0003-signedrelease-appid.patch` — signedRelease installs as `org.videolan.vlc.custom`
- `patches/0004-dark-theme.patch` — force dark (night) theme

## License

VLC for Android is free software under the terms in upstream's `COPYING`
(GPL; libvlc is LGPL). This private build inherits those terms.
