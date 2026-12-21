# Soundspace Piano — Workflow (What & How)

> Goal: a piano learning/playing app in this repo, modelled on **VMPK**
> (Virtual MIDI Piano Keyboard) and VirtualPiano.net-style full-range typing —
> adjustable 2–5 octaves, octave shifting, bold computer-key labels on the
> piano keys **and** inside the falling blocks, real-piano sound, MIDI upload,
> and a Wait Mode that freezes until you press the exact shown key.
> Finally packaged as a downloadable **Linux AppImage**.

Status: **Phase 0–5 implemented as v1** (`piano.html` + `piano.css` + `piano.js`
+ `piano-core.js`). Packaging (Phase 6/7) is the next step, once you pick a track below.

---

## 0. Two tracks for "AppImage taking the VMPK code" — pick one

| | Track A (this repo, recommended) | Track B (upstream VMPK as-is) |
|---|---|---|
| What | Our web piano (this workflow) wrapped in Electron/Tauri, bundled offline | The real VMPK program |
| Sound | Salamander Grand samples bundled (≈1.9 MB) or built-in synth fallback | VMPK needs a FluidSynth soundfont / external MIDI synth |
| Learning features | Falling notes, Wait Mode, demos, MIDI + VirtualPiano text-sheet — VMPK has none of these | Plain keyboard instrument, no lessons |
| License | This repo is MIT. We **reimplement VMPK's concepts** (keyboard maps, octave shift) from scratch in JS — no VMPK source text is copied | VMPK is **GPL** — fine to download/run, but its code cannot be merged into this MIT repo |
| AppImage | We build it in Phase 6 below | Download VMPK's AppImage from its SourceForge page, or build from source (Qt6 + CMake + FluidSynth dev libs) |

**Recommendation:** Track A. VMPK is used as the *design reference* for the
keyboard engine (its XML keyboard-map idea becomes our JS map tables), which is
also what the v1 code already does.

---

## 1. What VMPK does → what we take from it

VMPK facts that shaped this design (vmpk.sourceforge.io):

- It is a MIDI note generator/receiver: mouse clicks **and** the computer
  keyboard play notes; the default QWERTY map covers **~2.5 octaves**
  (bottom row = white keys, row above = black keys, top letter row = white
  keys an octave higher).
- The keyboard map is **data** (XML files in VMPK; a JS table here), swappable
  at runtime; base octave, transpose and velocity are settings; the last-used
  map is remembered.

| VMPK concept | Our web equivalent |
|---|---|
| Piano widget (mouse/touch input) | Click/tap piano keys → noteOn/noteOff |
| Alphanumeric keyboard map (XML) | `buildVirtualPianoMap()` / `buildDawMap()` in `piano-core.js` |
| Base octave + transpose settings | Octave −/+ buttons and `←` / `→` arrows (toolbar) |
| Configurable keys-per-piano (0.6.0+) | Toolbar octaves selector: **2 / 3 / 4 / 5** |
| Velocity fixed for computer keys | 0.8 for typed keys, 0.85 for mouse, song velocity from file |
| Note highlight on incoming MIDI/events | Piano keys flash for song notes; Wait-Mode targets pulse |

Added on top (learning layer VMPK doesn't have): falling-notes canvas,
Wait Mode, 3 demos, `.mid` upload, VirtualPiano text-sheet paste.

## 2. Architecture

```text
INPUT SOURCES                KEYBOARD MAP              SOUND
┌────────────────┐  event.code ┌──────────────────┐  midi ┌───────────────────────┐
│ Computer keys  │ ──────────► │ piano-core.js    │ ────► │ Tone.Sampler          │
│ Mouse / touch  │ ──────────► │  - VP full-range │       │  Salamander Grand CDN │
│ Song scheduler │ ──────────► │  - DAW (VMPK-like)       │  + PolySynth fallback │
└────────────────┘             └──────────────────┘       └───────────────────────┘

SONG SOURCES                 UNIFIED SONG FORMAT       PLAYBACK
┌────────────────┐  notes[]    ┌──────────────────┐     ┌───────────────────────┐
│ 3 built-in     │ ──────────► │ {midi, start(s), │ ──► │ Own clock (rAF)       │
│ .mid (@tonejs) │ ──────────► │  dur(s), vel}[]  │     │  ├─ falling blocks    │
│ VP text sheet  │ ──────────► │ duration, span   │     │  ├─ key flash         │
└────────────────┘             └──────────────────┘     │  └─ Wait Mode freeze  │
                                                        └───────────────────────┘
```

Everything music-related that is *pure* (maps, ranges, sheet parser, demo
songs, grouping) lives in `piano-core.js` with no DOM/Tone dependencies, so it
is unit-tested with plain Node (`scripts/test-piano-core.mjs`). UI/audio/canvas
live in `piano.js`. A later refactor can split `piano.js` further without
touching the core.

## 3. Keyboard layouts (the heart of the app)

Matching uses **`event.code`** (physical key position, e.g. `KeyT`,
`Digit1`) + the Shift state — never `event.key` alone — so labels stay correct
on any OS layout for the *position*, and Shift+1 correctly means `!`.
Assumes a US QWERTY layout for the printed symbols (documented in-app help).

### 3a. VirtualPiano (full-range) layout

White keys consume the unshifted characters in row order:

```text
1 2 3 4 5 6 7 8 9 0 | q w e r t y u i o p | a s d f g h j k l ; | z x c v b n m , . /
```

A black key is **Shift + the white key to its left** (skipped after E and B,
where no black key exists). Example, starting at C3:

```text
C3=1  C#3=! (Shift+1)  D3=2  D#3=@  E3=3  F3=4  F#3=$  G3=5  G#3=%  A3=6  A#3=^  B3=7
C4=8  C#4=*  D4=9  D#4=(  E4=0  F4=q  F#4=Q  G4=w ... continues down the rows ...
```

Capacity: 40 white-key characters ≥ the 36 white keys of a 5-octave piano, so
the full range is typable. This is the same idea as VirtualPiano.net
(`1`–`m` typing across 5+ octaves).

### 3b. DAW 2-octave layout (VMPK-default style)

Bottom row = lower octave, row above = its black keys, Q-row = octave above:

```text
z s x d c v g b h n j m , l . ; /     (C … E of next octave)
q 2 w 3 e r 5 t 6 y 7 u i 9 o 0 p     (C … E, two octaves up)
```

No Shift needed. Typed range is ~2⅓ octaves anchored at the displayed range's
start — in DAW mode with 3–5 displayed octaves, keys outside the typed window
show only their note name. Switch to VirtualPiano layout for full-range typing.

### 3c. Octave count & shift rules

- Display range is always `C(start) … C(start + octaves)`, clamped inside the
  real piano (C1–C8 window; smallest start C1, largest start depends on size).
- `−` / `+` buttons and `←` / `→` shift the whole window by one octave
  (clamped). Every label on keys and falling blocks is recomputed instantly.
- Arrow keys are ignored while typing in the text-sheet box / form fields.
- **Auto-fit on song load:** loading a demo, MIDI or sheet picks the smallest
  octave count (2–5) and start-C that contain the whole song, and updates the
  toolbar. You can override it afterwards; labels follow.
- **Wait Mode auto-frame:** if the next required note is outside the typed
  window, the window shifts by octaves until it contains that note.

## 4. Sound

- Primary: `Tone.Sampler` + Salamander Grand from
  `https://tonejs.github.io/audio/salamander/` — files
  `A0, C1, Ds1, Fs1, A1, … C7, Ds7, Fs7, A7, C8` (30 samples, ≈1.9 MB total;
  the sampler pitch-shifts between sampled notes). Audio starts only after a
  user gesture (`Tone.start()`), per browser rules.
- CDN: `tone@15.1.22/build/Tone.js` (global `Tone`) via jsDelivr.
- Fallback: if Tone/the samples fail or time out (offline, blocked CDN), a
  `Tone.PolySynth` piano-ish synth takes over and the status line says so —
  the app never goes silent. Workflows/tests must not assume the CDN loaded.
- Volume slider maps to `Tone.Destination.volume`.

## 5. Songs, falling notes & Wait Mode

### Unified format
Every source becomes `notes[] = {midi, start, dur, vel}` in **seconds**,
sorted, plus total duration. Demos/sheets are authored in beats × tempo.

### Sources
1. **Built-ins:** Twinkle Twinkle Little Star, Ode to Joy (first phrase),
   Happy Birthday — encoded as `[noteName, beats]` in `piano-core.js`.
2. **MIDI upload:** `new Midi(arrayBuffer)` from `@tonejs/midi@2.0.28`
   (dynamically imported from jsDelivr `+esm`; all tracks merged). Errors are
   reported in-app; a blocked parser CDN does not break demos/sheets.
3. **VirtualPiano text sheet:** paste e.g. `[et] u o - g`. Grammar:
   whitespace-separated tokens = 1 beat each; `[…]` = chord; `-` alone = rest;
   lowercase/digits/punctuation = white key, UPPERCASE/shifted symbols
   (`! @ # $ % ^ & * ( ) < > ? :`) = black key (Shift+ that white key).
   A "sheet starts at C…" selector anchors the sheet (default C4).
   Tempo 500 ms/beat, scaled by the speed slider at playback.

### Falling notes (canvas)
Lanes are computed from the same white-key geometry as the piano below
(black lanes centred on white-key boundaries), so blocks land exactly on
their keys. Each block shows its **computer-key label in bold** (or the note
name, dimmed, when the note is outside the typed window). ~2.2 s look-ahead,
block height ∝ note duration. The piano + canvas share one horizontally
scrolling stage so lanes never drift on small screens.

### Playback clock & Wait Mode
- One `requestAnimationFrame` clock advances `songTime` (× speed slider).
  Auto mode: notes trigger when the clock crosses their start.
- **Wait Mode state machine:** notes are grouped by start time (±30 ms).
  When the clock reaches the next group's start, time **freezes** and the
  target key(s) pulse. Pressing the exact computer key (physical code +
  Shift state) **or clicking/tapping the piano key** satisfies that note;
  chords need every note pressed once. Wrong keys flash an error counter but
  don't advance. Completion resumes the clock from that group's end.
- Pause/Stop release all song-triggered notes; Stop rewinds to 0.

## 6. UI spec (toolbar, top → bottom)

1. Header: title, sampler status pill, link back to Soundspace Studio.
2. Stage: falling-notes canvas over the piano (shared scroll stage).
3. Transport: Play/Pause, Stop, progress bar, speed slider (0.5–1.5×).
4. Piano controls: octaves segmented **2·3·4·5**, layout segmented
   **VirtualPiano | DAW 2-Oct**, octave **− / +** with range readout (`C3–C5`).
5. Song controls: demo dropdown, **Upload .mid**, Wait Mode toggle,
   "Paste VirtualPiano sheet" toggle → textarea + anchor selector + Load +
   example button.
6. Help card: both layout tables (live-generated from the active map),
   arrow/space shortcuts, US-layout note.

Bold labels: computer key is the big label on every piano key and inside
every falling block; note name is the small secondary label.

## 7. Phased build plan

- [x] **Phase 0 — Workflow** (this file) + decisions (Track A vs B, GPL note).
- [x] **Phase 1 — Core engine** (`piano-core.js`): note maths, both keyboard
      maps, range clamping, text-sheet parser, demo songs, grouping.
      Verified by `node scripts/test-piano-core.mjs`.
- [x] **Phase 2 — Piano UI + audio** (`piano.html/css/js`): resizable piano,
      mouse/touch + typing, octave/size controls, live label refresh,
      Salamander sampler with synth fallback.
- [x] **Phase 3 — Falling notes + transport** (canvas, clock, speed, progress).
- [x] **Phase 4 — Wait Mode** (freeze/press-to-continue, chords, auto-frame).
- [x] **Phase 5 — Song sources**: 3 demos, `.mid` upload, VP text-sheet paste.
- [ ] **Phase 6 — Polish**: save settings (localStorage), sustain pedal (hold
      Space? — needs care, Space is Play), record-your-playing to .mid,
      Web MIDI input device support (the real VMPK use-case), merge piano as a
      tab inside the main Soundspace `index.html`.
- [ ] **Phase 7 — AppImage (Track A):**
  1. `npm init` + install `electron-builder`; copy `piano.*` (and later index)
     as the app entry; **bundle Tone.js and the 30 Salamander files locally**
     (≈1.9 MB) so the AppImage works fully offline — no CDN at runtime.
  2. `electron-builder --linux AppImage`; test on a clean machine/VM:
     typing labels (US layout), sound with no network, Wait Mode.
  3. Alternative lighter wrapper: Tauri (smaller binary, Rust toolchain).
- [ ] **Phase 7B — Upstream VMPK AppImage (Track B, optional):** download the
      official VMPK AppImage from SourceForge; if unavailable, build from
      source (`sudo apt install qt6-base-dev cmake fluidsynth libfluidsynth-dev
      portaudio19-dev libasound2-dev` → clone VMPK → `cmake && make` →
      `linuxdeploy`/`appimagetool`). Kept **out** of this MIT repo (GPL).

## 8. File map (this repo)

```text
WORKFLOW.md               this plan
piano.html                piano app page (standalone; future: AppImage entry / merged tab)
piano.css                 piano page styles (matches Soundspace palette)
piano.js                  UI, Tone audio, canvas, playback clock, Wait Mode
piano-core.js             pure logic: note maths, keyboard maps, sheet parser, demos
scripts/test-piano-core.mjs   Node unit tests for piano-core.js
index.html / styles.css / app.js   existing Soundspace Studio (unchanged)
```

## 9. Manual QA checklist (per release)

- [ ] 2/3/4/5 octaves × both layouts: every label matches the help tables.
- [ ] `←`/`→` and `−`/`+` shift; labels update; range clamps at C1/C8 edges.
- [ ] Shifted black keys in VP layout (`!`, `$`, `T`, …) sound the right note;
      CapsLock uppercase letters also work.
- [ ] Typing in the sheet textarea does **not** trigger piano notes/arrows.
- [ ] Demos auto-fit the range; Wait Mode: right key advances, wrong key
      errors, chord demo `[et]` needs both keys; out-of-window note auto-shifts.
- [ ] A real multi-track `.mid` plays; a corrupt file shows an error, not a crash.
- [ ] Sheet `[et] u o - g` loads and plays the expected notes.
- [ ] Airplane-mode / blocked-CDN run: synth fallback sounds, status says so.
- [ ] Phone/touch: keys tap-play, stage scrolls horizontally at 5 octaves,
      lanes still align with keys after resize/rotation.

## 10. Risks & open questions

- **US-layout assumption** for symbols (`!`, `@`, …): on other layouts the
  *positions* still map correctly via `event.code`, only printed symbols differ.
- **DAW layout + >2 octaves:** some displayed keys are untypable by design
  (documented in-app); VP layout is the full-range answer.
- **CDN dependence (v1):** Tone, Salamander and the MIDI parser load from
  CDNs; Phase 7 bundles them for the AppImage. Synth fallback covers outages.
- **GPL boundary:** keep it clean — concepts yes, VMPK source text no.
- Decision needed from owner: **Track A vs 7B**, and whether the piano should
  later merge into the main Soundspace page as a tab.
