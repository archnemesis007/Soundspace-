# Soundspace

Mobile-first **Spatial Audio Studio & Dolby Atmos Setup Guide** tuned for **modern Android phones** (defaulting to **built-in dual stereo speakers**, with a quick Headphones toggle).

Runs 100% client-side using the Web Audio API — no backend, no uploads, no build step, and no GitHub compute required.

## Status

- **Done:** Static web app (`index.html`, `styles.css`, `app.js`) with 10-band EQ, Dolby-inspired presets (Movie, Music, Game, Voice, Flat), stereo widener, procedural room reverb, safe phone-speaker bass enhance + soft limiter, local audio file player, built-in spatial ambient demo, real-time spectrum visualizer, Stereo/Surround Test Lab, and a Phone Dolby Atmos Setup Guide.
- **Next:** Optional PWA manifest + offline service worker and custom user preset saving in `localStorage`.
- **Known limitations:** Browser Web Audio cannot replace Android's system-wide Dolby Atmos driver or decode proprietary Dolby codecs. Use this app alongside your phone's built-in *Settings → Sound & vibration → Dolby Atmos* toggle.

## Audio Export Preference

- When requested to produce a **final downloadable audio file**, export it as **192 kbps MP3 or AAC** (~14 MB for 10 minutes) instead of raw uncompressed WAV (~101 MB).
- Convert a rendered WAV locally with `ffmpeg`:
  ```bash
  ffmpeg -i output/piano_bansuri_10min.wav -b:a 192k output/piano_bansuri_10min.mp3
  ```
- Keep generated audio files inside `output/` (gitignored) or publish them as GitHub Releases — never commit large binaries to git.

## How to Run

### Live Preview
Start a static server bound to `0.0.0.0`:
```bash
python3 -m http.server 8000 --bind 0.0.0.0
```

### Local Machine
Open `index.html` directly in a modern browser, or serve the folder:
```bash
python3 -m http.server 8000
```
Then visit `http://localhost:8000`.

### Dependencies
Zero external packages or build tools required (pure HTML, CSS, and vanilla JavaScript).

## Folder Structure

```text
Soundspace-/
├── index.html      # App layout (Studio, Test Lab, Setup Guide)
├── styles.css      # Mobile-first dark responsive UI
├── app.js          # Web Audio DSP chain, EQ, visualizer, test tones
├── CHANGELOG.md    # Project history
├── .gitignore
└── README.md
```

## Personal VLC Build (Linux)

This repo also carries `vlc-linux/` — tooling and patches for a private,
customized VLC for Linux (redesigned network stream dialog, tuned streaming
defaults). See [vlc-linux/README.md](vlc-linux/README.md). The same treatment
exists for Android in `vlc-android/` (redesigned stream panel, save-to-downloads)
— see [vlc-android/README.md](vlc-android/README.md).
The VLC sources themselves are copied read-only into `vlc-src/` /
`vlc-android-src/` and are never committed.

## License

MIT License. All audio demos and impulse responses are procedurally generated at runtime — no copyrighted media is included.
