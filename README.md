# Soundspace

Mobile-first **Spatial Audio Studio & Dolby Atmos Setup Guide** tuned for the **Motorola Edge 60 Fusion** (defaulting to **built-in dual stereo speakers**, with a quick Headphones toggle).

Runs 100% client-side using the Web Audio API — no backend, no uploads, no build step, and no GitHub compute required.

## Piano App (`piano.html`) — new

A type-to-play piano modelled on VMPK / VirtualPiano.net (`piano.html` + `piano.css` + `piano.js` + pure-logic `piano-core.js`):

- **Adjustable size:** 2 / 3 / 4 / 5 octaves in the toolbar, plus octave shift with `−`/`+` buttons or `←`/`→` keys; labels update instantly.
- **Two keyboard layouts:** VirtualPiano full-range (`1–0`, `q–p`, `a–l;`, `z–m,./`, black key = Shift + left white key) and DAW 2-octave VMPK-style (`z…m` / `q…u`, no Shift).
- **Bold key labels** on every piano key **and** inside every falling block.
- **Real piano sound:** Tone.js Salamander Grand sampler (CDN) with an automatic synth fallback when offline.
- **Learning:** falling notes, 3 built-in demos (Twinkle, Ode to Joy, Happy Birthday), `.mid` upload via `@tonejs/midi`, VirtualPiano text-sheet paste (e.g. `[et] u o`), speed control, and **Wait Mode** that freezes until you press the exact shown key (physical key + Shift, or tap the piano key).
- Full plan, architecture and the AppImage packaging tracks (build our own vs upstream VMPK): see **[WORKFLOW.md](WORKFLOW.md)**.
- Core logic tests: `node scripts/test-piano-core.mjs`.

## Status

- **Done:** Static web app (`index.html`, `styles.css`, `app.js`) with 10-band EQ, Dolby-inspired presets (Movie, Music, Game, Voice, Flat), stereo widener, procedural room reverb, safe phone-speaker bass enhance + soft limiter, local audio file player, built-in spatial ambient demo, real-time spectrum visualizer, Stereo/Surround Test Lab, and Motorola Edge 60 Fusion Setup Guide.
- **Done:** Piano app v1 (`piano.html`) as above — see WORKFLOW.md Phases 0–5.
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

### Arena Preview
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
├── piano.html      # Piano app page (adjustable octaves, falling notes, Wait Mode)
├── piano.css       # Piano page styles
├── piano.js        # Piano UI, Tone.js audio, canvas, playback clock
├── piano-core.js   # Pure logic: keyboard maps, ranges, sheet parser, demos
├── WORKFLOW.md     # Piano workflow: VMPK analysis, architecture, phased plan, AppImage tracks
├── scripts/
│   ├── generate_piano_bansuri.py
│   └── test-piano-core.mjs   # Node unit tests for piano-core.js
├── CHANGELOG.md    # Project history
├── .gitignore
└── README.md
```

## License

MIT License. All audio demos and impulse responses are procedurally generated at runtime — no copyrighted media is included.
