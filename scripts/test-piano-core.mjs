// Node unit tests for piano-core.js — run: node scripts/test-piano-core.mjs
import { createRequire } from "node:module";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const C = require("../piano-core.js");

let passed = 0;
function eq(actual, expected, msg) {
  assert.equal(actual, expected, `${msg} (got ${actual}, expected ${expected})`);
  passed++;
}
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed++;
}

// --- note name <-> midi ---
eq(C.nameToMidi("C4"), 60, "C4 = 60");
eq(C.nameToMidi("A4"), 69, "A4 = 69");
eq(C.nameToMidi("F#4"), 66, "F#4 = 66");
eq(C.nameToMidi("Db4"), 61, "Db4 = 61");
eq(C.midiToName(60), "C4", "60 = C4");
eq(C.midiToName(61), "C#4", "61 = C#4");
eq(C.midiToName(21), "A0", "21 = A0");
eq(C.midiToName(108), "C8", "108 = C8");
for (const n of ["C2", "E3", "G#3", "B5", "F#6"]) eq(C.midiToName(C.nameToMidi(n)), n, `roundtrip ${n}`);
ok(C.isBlack(61) && !C.isBlack(60) && C.isBlack(66) && !C.isBlack(64), "isBlack");

// --- ranges ---
const r2 = C.rangeFor(2, 48);
eq(r2.start, 48, "2-oct start C3");
eq(r2.end, 72, "2-oct end C5");
eq(r2.whiteCount, 15, "2 octaves = 15 white keys");
const r5 = C.rangeFor(5, 24);
eq(r5.whiteCount, 36, "5 octaves = 36 white keys");
eq(C.rangeFor(5, 108).start, 48, "5-oct start clamps so top = C8");
eq(C.rangeFor(2, 0).start, 24, "start clamps at C1");

// --- VirtualPiano map (starting C3 = 48) ---
const vp = C.buildVirtualPianoMap(48, 72);
eq(C.labelForMidi(vp, 48), "1", "VP C3 = 1");
eq(C.labelForMidi(vp, 49), "!", "VP C#3 = Shift+1 = !");
eq(C.labelForMidi(vp, 50), "2", "VP D3 = 2");
eq(C.lookupMidi(vp, "Digit1", true), 49, "VP Shift+Digit1 → C#3");
eq(C.lookupMidi(vp, "Digit1", false), 48, "VP Digit1 → C3");
eq(C.lookupMidi(vp, "Digit4", true), 54, "VP Shift+4 ($ = F#3 = 54)");
eq(C.labelForMidi(vp, 59), "7", "VP B3 = 7");
eq(C.labelForMidi(vp, 60), "8", "VP C4 = 8");
eq(C.labelForMidi(vp, 65), "q", "VP F4 = q (row continues)");
eq(C.labelForMidi(vp, 66), "Q", "VP F#4 = Q");
eq(C.lookupMidi(vp, "KeyQ", true), 66, "VP Shift+Q → F#4");
// E and B have no black key after them: no mapping for '#' (E#) as a note
eq(C.lookupMidi(vp, "Digit3", true), null, "VP Shift+3 (#) maps to nothing (E#)");

// full 5-octave VP range fully mappable
const vp5 = C.buildVirtualPianoMap(24, 84);
for (let m = 24; m <= 84; m++) ok(C.labelForMidi(vp5, m), `VP 5-octave maps midi ${m}`);

// --- DAW map (anchor C3 = 48) ---
const daw = C.buildDawMap(48);
eq(C.labelForMidi(daw, 48), "z", "DAW C3 = z");
eq(C.labelForMidi(daw, 49), "s", "DAW C#3 = s");
eq(C.labelForMidi(daw, 59), "m", "DAW B3 = m");
eq(C.labelForMidi(daw, 60), "q", "DAW C4 = q");
eq(C.labelForMidi(daw, 61), "2", "DAW C#4 = 2");
eq(C.lookupMidi(daw, "KeyZ", false), 48, "DAW z → C3");
eq(C.lookupMidi(daw, "KeyZ", true), 48, "DAW works with Shift held too");
eq(C.lookupMidi(daw, "KeyT", false), 67, "DAW t → G4");

// --- effectiveShift (CapsLock) ---
eq(C.effectiveShift("KeyT", "T", false), true, "CapsLock T counts as shifted");
eq(C.effectiveShift("KeyT", "t", false), false, "lowercase t unshifted");
eq(C.effectiveShift("Digit1", "!", true), true, "Shift+1 shifted");

// --- text sheet parser ---
const sheet = C.parseTextSheet("[et] u o - g", 60); // anchored C4: C4=1 D4=2 E4=3 F4=4 G4=5 A4=6 B4=7 C5=8...
eq(sheet.notes.length, 5, "sheet: [et](2) + u + o + g = 5 notes");
const chord = sheet.notes.filter((n) => n.startBeat === 0);
eq(chord.length, 2, "sheet [et] is a 2-note chord at beat 0");
ok(chord[0].midi !== chord[1].midi, "chord notes differ");
ok(sheet.notes.every((n) => n.startBeat !== 3), "sheet rest '-' leaves beat 3 empty");
ok(sheet.notes.some((n) => n.startBeat === 4), "sheet g sounds at beat 4 after the rest");
const sheet2 = C.parseTextSheet("1 ! 2", 48);
eq(sheet2.notes[0].midi, 48, "sheet '1' = anchor C");
eq(sheet2.notes[1].midi, 49, "sheet '!' = C# (black key)");
eq(sheet2.notes[2].midi, 50, "sheet '2' = D");

// --- demos & grouping ---
for (const song of C.DEMO_SONGS) {
  const secs = C.beatsToSeconds(song.notes, 0.5);
  ok(secs.length > 10, `${song.title} has notes`);
  ok(secs.every((n) => Number.isFinite(n.midi) && n.dur > 0), `${song.title} valid`);
  const span = C.songSpan(secs);
  ok(span.max > span.min && span.duration > 5, `${song.title} span/duration sane`);
}
const tw = C.beatsToSeconds(C.DEMO_SONGS[0].notes, 0.5);
eq(tw[0].midi, 60, "Twinkle starts on C4");
eq(tw[2].midi, 67, "Twinkle third note is G4");
const groups = C.groupNotes([
  { midi: 60, start: 1, dur: 0.5 }, { midi: 64, start: 1.01, dur: 0.5 },
  { midi: 67, start: 2, dur: 0.5 },
]);
eq(groups.length, 2, "groupNotes merges near-simultaneous starts");
eq(groups[0].notes.length, 2, "chord group has 2 notes");

// --- fitRange ---
const fit = C.fitRange(60, 79, 2); // C4..G5 (Happy Birthday-ish)
ok(fit.start <= 60 && fit.start + fit.octaves * 12 >= 79, "fitRange contains song");
ok(fit.octaves >= 2 && fit.octaves <= 5, "fitRange octaves within 2..5");

console.log(`piano-core: all ${passed} assertions passed`);
