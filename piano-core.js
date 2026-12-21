/*
 * Soundspace Piano — pure core logic (no DOM, no Tone.js).
 *
 * Keyboard maps are data tables built by functions here, in the spirit of
 * VMPK's swappable XML keyboard maps, reimplemented from scratch for the web:
 *   - buildVirtualPianoMap(): full-range layout (VirtualPiano.net style).
 *       White keys take the unshifted characters in row order:
 *         1..0 q..p a..l ; z..m , . /
 *       A black key is Shift + the white key to its left (none after E/B).
 *   - buildDawMap(): VMPK/DAW style ~2.3-octave layout (no Shift needed).
 *       Bottom row = lower octave whites with blacks on the row above,
 *       Q row = octave above.
 *
 * A map is { byCode: {"KeyT:u": midi, "KeyT:s": midi}, byMidi: {midi: {code, shift, label}} }.
 * Matching uses the physical event.code plus Shift state, never event.key alone.
 * Loadable in the browser (window.PianoCore) and in Node (module.exports).
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) module.exports = factory();
  else root.PianoCore = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const BLACK_PITCH_CLASSES = new Set([1, 3, 6, 8, 10]); // C# D# F# G# A#
  const PIANO_LOW = 21; // A0
  const PIANO_HIGH = 108; // C8
  const MIN_START = 24; // C1 — ranges always start/end on C

  function isBlack(midi) {
    return BLACK_PITCH_CLASSES.has(((midi % 12) + 12) % 12);
  }

  function midiToName(midi) {
    const name = NOTE_NAMES[((midi % 12) + 12) % 12];
    return name + (Math.floor(midi / 12) - 1);
  }

  function nameToMidi(name) {
    if (typeof name !== "string") return NaN;
    const m = name.trim().match(/^([A-Ga-g])(#{1,2}|b|bb|x)?(-?\d+)$/);
    if (!m) return NaN;
    const base = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }[m[1].toUpperCase()];
    let acc = 0;
    const accStr = m[2] || "";
    if (accStr === "##" || accStr === "x") acc = 2;
    else if (accStr === "#") acc = 1;
    else if (accStr === "b") acc = -1;
    else if (accStr === "bb") acc = -2;
    return base + acc + (parseInt(m[3], 10) + 1) * 12;
  }

  /** Clamp a start-C so [start, start + octaves*12] stays inside C1..C8. */
  function clampStart(startMidi, octaves) {
    const maxStart = PIANO_HIGH - octaves * 12;
    const snapped = Math.round(startMidi / 12) * 12; // snap down-ish to a C
    const cStart = snapped - ((((snapped % 12) + 12) % 12) === 0 ? 0 : 0);
    void cStart;
    return Math.max(MIN_START, Math.min(maxStart, snapped));
  }

  function rangeFor(octaves, startMidi) {
    const start = clampStart(startMidi, octaves);
    const end = start + octaves * 12;
    const all = [];
    const whites = [];
    for (let m = start; m <= end; m++) {
      all.push(m);
      if (!isBlack(m)) whites.push(m);
    }
    return { start, end, all, whites, whiteCount: whites.length };
  }

  // Physical US-QWERTY keys in VirtualPiano white-key order.
  // [code, unshiftedLabel, shiftedLabel]
  const VP_PHYSICAL = [
    ["Digit1", "1", "!"], ["Digit2", "2", "@"], ["Digit3", "3", "#"], ["Digit4", "4", "$"],
    ["Digit5", "5", "%"], ["Digit6", "6", "^"], ["Digit7", "7", "&"], ["Digit8", "8", "*"],
    ["Digit9", "9", "("], ["Digit0", "0", ")"],
    ["KeyQ", "q", "Q"], ["KeyW", "w", "W"], ["KeyE", "e", "E"], ["KeyR", "r", "R"],
    ["KeyT", "t", "T"], ["KeyY", "y", "Y"], ["KeyU", "u", "U"], ["KeyI", "i", "I"],
    ["KeyO", "o", "O"], ["KeyP", "p", "P"],
    ["KeyA", "a", "A"], ["KeyS", "s", "S"], ["KeyD", "d", "D"], ["KeyF", "f", "F"],
    ["KeyG", "g", "G"], ["KeyH", "h", "H"], ["KeyJ", "j", "J"], ["KeyK", "k", "K"],
    ["KeyL", "l", "L"], ["Semicolon", ";", ":"],
    ["KeyZ", "z", "Z"], ["KeyX", "x", "X"], ["KeyC", "c", "C"], ["KeyV", "v", "V"],
    ["KeyB", "b", "B"], ["KeyN", "n", "N"], ["KeyM", "m", "M"],
    ["Comma", ",", "<"], ["Period", ".", ">"], ["Slash", "/", "?"],
  ];

  function emptyMap() {
    return { byCode: {}, byMidi: {} };
  }

  function addToMap(map, code, shift, midi, label) {
    map.byCode[code + ":" + (shift ? "s" : "u")] = midi;
    if (!map.byMidi[midi]) map.byMidi[midi] = { code, shift, label };
  }

  /** Full-range VirtualPiano map for a C..C range. startMidi must be a C. */
  function buildVirtualPianoMap(startMidi, endMidi) {
    const map = emptyMap();
    let whiteIdx = 0;
    for (let midi = startMidi; midi <= endMidi; midi++) {
      if (!isBlack(midi)) {
        const phys = VP_PHYSICAL[whiteIdx++];
        if (!phys) break; // ran out of physical white keys (should not happen ≤5 octaves)
        addToMap(map, phys[0], false, midi, phys[1]);
      } else {
        const prev = VP_PHYSICAL[whiteIdx - 1];
        if (!prev) continue;
        addToMap(map, prev[0], true, midi, prev[2]);
      }
    }
    return map;
  }

  // DAW/VMPK-style map. [code, label, semitone offset from anchor C]
  // Canonical entries first (used for reverse labels); bottom-row extension
  // keys (Comma…Slash) alias the same notes as the Q row, as in real DAWs.
  const DAW_ENTRIES = [
    // lower octave: bottom row whites, home-row blacks
    ["KeyZ", "z", 0], ["KeyS", "s", 1], ["KeyX", "x", 2], ["KeyD", "d", 3],
    ["KeyC", "c", 4], ["KeyV", "v", 5], ["KeyG", "g", 6], ["KeyB", "b", 7],
    ["KeyH", "h", 8], ["KeyN", "n", 9], ["KeyJ", "j", 10], ["KeyM", "m", 11],
    // upper octave: Q row whites, number-row blacks
    ["KeyQ", "q", 12], ["Digit2", "2", 13], ["KeyW", "w", 14], ["Digit3", "3", 15],
    ["KeyE", "e", 16], ["KeyR", "r", 17], ["Digit5", "5", 18], ["KeyT", "t", 19],
    ["Digit6", "6", 20], ["KeyY", "y", 21], ["Digit7", "7", 22], ["KeyU", "u", 23],
    ["KeyI", "i", 24], ["Digit9", "9", 25], ["KeyO", "o", 26], ["Digit0", "0", 27],
    ["KeyP", "p", 28],
    // aliases (same notes reachable from the bottom row continuation)
    ["Comma", ",", 12], ["KeyL", "l", 13], ["Period", ".", 14],
    ["Semicolon", ";", 15], ["Slash", "/", 16],
  ];

  function buildDawMap(anchorMidi) {
    const map = emptyMap();
    for (const [code, label, offset] of DAW_ENTRIES) {
      addToMap(map, code, false, anchorMidi + offset, label);
      // DAW keys work with or without Shift held (letter case irrelevant).
      map.byCode[code + ":s"] = anchorMidi + offset;
    }
    return map;
  }

  function buildMap(layout, range) {
    return layout === "daw"
      ? buildDawMap(range.start)
      : buildVirtualPianoMap(range.start, range.end);
  }

  /** Effective Shift for an event: real Shift, or CapsLock-produced uppercase letter. */
  function effectiveShift(code, key, shiftKey) {
    if (shiftKey) return true;
    if (key && key.length === 1 && code && code.indexOf("Key") === 0) {
      return key >= "A" && key <= "Z";
    }
    return false;
  }

  function lookupMidi(map, code, shift) {
    if (!code) return null;
    const v = map.byCode[code + ":" + (shift ? "s" : "u")];
    return v === undefined ? null : v;
  }

  function labelForMidi(map, midi) {
    const hit = map.byMidi[midi];
    return hit ? hit.label : null;
  }

  /**
   * Parse a VirtualPiano.net-style text sheet.
   * Tokens (whitespace separated) = 1 beat each; "[abc]" = chord;
   * "-" alone = rest (1 beat). Lowercase/digits/;,. / = white keys in
   * VP_PHYSICAL order from anchorMidi (a C); UPPERCASE and shifted symbols
   * (!@#$%^&*()<>?:) = black key = Shift+ that physical white key.
   * Returns { notes: [{midi,startBeat,durBeats,vel}], unmapped: n }.
   */
  function parseTextSheet(text, anchorMidi) {
    const labelToMidi = {};
    let whiteIdx = 0;
    // Build the widest span the physical keys allow from the anchor.
    for (let midi = anchorMidi; midi <= PIANO_HIGH && whiteIdx < VP_PHYSICAL.length; midi++) {
      const phys = VP_PHYSICAL[whiteIdx];
      if (!isBlack(midi)) {
        labelToMidi[phys[1]] = midi;
        whiteIdx++;
      } else if (whiteIdx > 0) {
        labelToMidi[VP_PHYSICAL[whiteIdx - 1][2]] = midi;
      }
    }

    const notes = [];
    let unmapped = 0;
    let beat = 0;
    const tokens = String(text || "").split(/\s+/).filter(Boolean);
    for (const token of tokens) {
      if (token === "-") {
        beat += 1;
        continue;
      }
      const chord = token.length > 1 && token[0] === "[" && token[token.length - 1] === "]";
      const chars = chord ? token.slice(1, -1).split("") : token.split("");
      let played = 0;
      for (const ch of chars) {
        const midi = labelToMidi[ch];
        if (midi === undefined) {
          unmapped++;
          continue;
        }
        notes.push({ midi, startBeat: beat, durBeats: 1, vel: 0.8 });
        played++;
      }
      if (played === 0) unmapped++;
      beat += 1;
    }
    return { notes, unmapped };
  }

  /** Convert beat-authored notes to seconds. Input: {midi,startBeat,durBeats,vel}. */
  function beatsToSeconds(notes, secondsPerBeat) {
    return notes
      .map((n) => ({
        midi: n.midi,
        start: n.startBeat * secondsPerBeat,
        dur: Math.max(0.08, n.durBeats * secondsPerBeat),
        vel: n.vel == null ? 0.8 : n.vel,
      }))
      .sort((a, b) => a.start - b.start || a.midi - b.midi);
  }

  /** Group notes whose starts are within `epsilon` seconds (for chords/Wait Mode). */
  function groupNotes(notes, epsilon) {
    const sorted = notes.slice().sort((a, b) => a.start - b.start || a.midi - b.midi);
    const groups = [];
    for (const n of sorted) {
      const g = groups[groups.length - 1];
      if (g && Math.abs(n.start - g.start) <= (epsilon == null ? 0.03 : epsilon)) {
        g.notes.push(n);
      } else {
        groups.push({ start: n.start, notes: [n] });
      }
    }
    return groups;
  }

  function songSpan(notes) {
    if (!notes.length) return null;
    let min = Infinity, max = -Infinity, end = 0;
    for (const n of notes) {
      if (n.midi < min) min = n.midi;
      if (n.midi > max) max = n.midi;
      end = Math.max(end, n.start + n.dur);
    }
    return { min, max, duration: end };
  }

  /**
   * Smallest display (2–5 octaves, C-start) containing [minMidi, maxMidi],
   * clamped to the piano. If the song is wider than 5 octaves, anchors at
   * the lowest C and lets Wait Mode auto-frame the rest.
   */
  function fitRange(minMidi, maxMidi, preferredOctaves) {
    const lowC = Math.floor(minMidi / 12) * 12;
    const highC = Math.ceil(maxMidi / 12) * 12;
    const needed = Math.max(2, Math.round((highC - lowC) / 12));
    let octaves = Math.min(5, Math.max(preferredOctaves || 2, needed));
    let start = clampStart(lowC, octaves);
    // If clamping pushed the start up, the low notes fall outside; prefer lowC.
    if (lowC + octaves * 12 >= highC && lowC >= MIN_START) start = lowC;
    return { octaves, start };
  }

  function seqToBeatNotes(seq) {
    // seq: [[nameOrNull, beats], ...] → beat notes
    const out = [];
    let beat = 0;
    for (const [name, beats] of seq) {
      const dur = beats || 1;
      if (name) out.push({ midi: nameToMidi(name), startBeat: beat, durBeats: dur, vel: 0.8 });
      beat += dur;
    }
    return out;
  }

  const DEMO_SONGS = [
    {
      id: "twinkle",
      title: "Twinkle Twinkle Little Star",
      notes: seqToBeatNotes([
        ["C4", 1], ["C4", 1], ["G4", 1], ["G4", 1], ["A4", 1], ["A4", 1], ["G4", 2],
        ["F4", 1], ["F4", 1], ["E4", 1], ["E4", 1], ["D4", 1], ["D4", 1], ["C4", 2],
        ["G4", 1], ["G4", 1], ["F4", 1], ["F4", 1], ["E4", 1], ["E4", 1], ["D4", 2],
        ["G4", 1], ["G4", 1], ["F4", 1], ["F4", 1], ["E4", 1], ["E4", 1], ["D4", 2],
        ["C4", 1], ["C4", 1], ["G4", 1], ["G4", 1], ["A4", 1], ["A4", 1], ["G4", 2],
        ["F4", 1], ["F4", 1], ["E4", 1], ["E4", 1], ["D4", 1], ["D4", 1], ["C4", 2],
      ]),
    },
    {
      id: "ode",
      title: "Ode to Joy — Beethoven (first phrase)",
      notes: seqToBeatNotes([
        ["E4", 1], ["E4", 1], ["F4", 1], ["G4", 1], ["G4", 1], ["F4", 1], ["E4", 1], ["D4", 1],
        ["C4", 1], ["C4", 1], ["D4", 1], ["E4", 1], ["E4", 1.5], ["D4", 0.5], ["D4", 2],
        ["E4", 1], ["E4", 1], ["F4", 1], ["G4", 1], ["G4", 1], ["F4", 1], ["E4", 1], ["D4", 1],
        ["C4", 1], ["C4", 1], ["D4", 1], ["E4", 1], ["D4", 1.5], ["C4", 0.5], ["C4", 2],
      ]),
    },
    {
      id: "birthday",
      title: "Happy Birthday",
      notes: seqToBeatNotes([
        ["G4", 0.75], ["G4", 0.25], ["A4", 1], ["G4", 1], ["C5", 1], ["B4", 2],
        ["G4", 0.75], ["G4", 0.25], ["A4", 1], ["G4", 1], ["D5", 1], ["C5", 2],
        ["G4", 0.75], ["G4", 0.25], ["G5", 1], ["E5", 1], ["C5", 1], ["B4", 1], ["A4", 2],
        ["F5", 0.75], ["F5", 0.25], ["E5", 1], ["C5", 1], ["D5", 1], ["C5", 2],
      ]),
    },
  ];

  return {
    NOTE_NAMES, PIANO_LOW, PIANO_HIGH,
    isBlack, midiToName, nameToMidi,
    clampStart, rangeFor, fitRange,
    buildVirtualPianoMap, buildDawMap, buildMap,
    effectiveShift, lookupMidi, labelForMidi,
    parseTextSheet, beatsToSeconds, groupNotes, songSpan,
    DEMO_SONGS, VP_PHYSICAL,
  };
});
