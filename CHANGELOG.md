# Changelog

## 0.2.0 — 2026-12-21
- Added `WORKFLOW.md`: full workflow for the piano app based on VMPK concepts (keyboard maps, base octave/transpose), architecture, layout specs, phased plan, and AppImage packaging tracks (our web app wrapped offline vs upstream GPL VMPK).
- Added Soundspace Piano v1 (`piano.html`/`piano.css`/`piano.js`/`piano-core.js`): adjustable 2–5 octaves with `←`/`→` octave shift; VirtualPiano full-range and DAW/VMPK 2-octave keyboard layouts with bold labels on keys and falling blocks; Tone.js Salamander Grand sampler with synth fallback; falling-notes canvas; 3 built-in demo songs; `.mid` upload via `@tonejs/midi`; VirtualPiano text-sheet paste; Wait Mode (freeze until the exact shown key is pressed, chords supported).
- Added `scripts/test-piano-core.mjs` (127 assertions, all passing) covering note maths, both keyboard maps, ranges, the text-sheet parser, demos and grouping.

## 0.1.1 — 2026-12-21
- Documented audio export preference: final downloadable audio files should be exported as **192 kbps MP3 / AAC** (~14 MB per 10 min) when requested.

## 0.1.0 — 2026-12-21
- Added Soundspace static web app tuned for Motorola Edge 60 Fusion built-in stereo speakers.
- Added 10-band graphic EQ with Movie, Music, Game, Voice, and Flat presets.
- Added stereo widener, procedural room reverb, safe bass shelf, and soft limiter.
- Added Stereo Speaker & Surround Test Lab (L, R, Center, Bass Sweep, SL, SR, 360° Orbit).
- Added built-in Spatial Ambient Demo synth and local audio file playback.
- Added Motorola Edge 60 Fusion system Dolby Atmos setup & tuning guide.
- Added `.gitignore`, `README.md`, and `CHANGELOG.md`.
