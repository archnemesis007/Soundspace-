/*
 * Soundspace Piano UI/audio engine.
 * Pure music logic (keyboard maps, ranges, parsers, demos) lives in
 * piano-core.js (window.PianoCore) — see WORKFLOW.md.
 * This file handles Tone.js audio (Salamander sampler + synth fallback),
 * piano DOM, falling-notes canvas, the playback clock and Wait Mode.
 */
(() => {
  "use strict";
  const Core = window.PianoCore;
  const $ = (id) => document.getElementById(id);

  const stageInner = $("stageInner");
  const pianoKeys = $("pianoKeys");
  const canvas = $("fallCanvas");
  const ctx = canvas.getContext("2d");
  const samplerStatus = $("samplerStatus");
  const nowPlaying = $("nowPlaying");
  const waitStatus = $("waitStatus");
  const btnPlay = $("btnPlay");
  const progressBar = $("progressBar");
  const speedRange = $("speedRange");
  const speedOut = $("speedOut");
  const volRange = $("volRange");
  const songSelect = $("songSelect");

  const LOOKAHEAD_SEC = 2.4;

  const state = {
    octaves: 2,
    startMidi: 48, // C3
    layout: "vp", // "vp" | "daw"
    range: null,
    map: null,
    song: null,
    playing: false,
    songTime: 0,
    speed: 1,
    waitMode: false,
    waiting: null, // {group, groupIdx, satisfied:Set<midi>, idxSet:Set}
    nextGroupIdx: 0,
    errors: 0,
  };

  const keyElByMidi = new Map();
  const whiteIndexByMidi = new Map();
  const sounding = new Map(); // midi -> {inst, count}
  let triggered = new Set(); // song note _idx already fired/passed
  let songSounding = new Set(); // song note _idx currently sounding via scheduler
  const downKeysByCode = new Map(); // event.code -> midi (free typing)
  const pointerHeld = new Map(); // pointerId -> midi

  function setSamplerStatus(text, live) {
    samplerStatus.textContent = text;
    samplerStatus.classList.toggle("live", !!live);
  }
  function setWaitStatus(text, isError) {
    waitStatus.textContent = text || "";
    waitStatus.classList.toggle("error", !!isError);
  }

  /* ---------------- Piano DOM ---------------- */

  function buildPiano() {
    const range = Core.rangeFor(state.octaves, state.startMidi);
    state.startMidi = range.start;
    state.range = range;
    state.map = Core.buildMap(state.layout, range);
    stageInner.style.minWidth = range.whiteCount * 36 + "px";

    pianoKeys.innerHTML = "";
    keyElByMidi.clear();
    whiteIndexByMidi.clear();

    range.whites.forEach((midi, wi) => {
      whiteIndexByMidi.set(midi, wi);
      const el = document.createElement("div");
      el.className = "white-key";
      el.dataset.midi = midi;
      el.innerHTML =
        '<span class="key-note"></span><span class="key-label"></span>';
      pianoKeys.appendChild(el);
      attachKeyEvents(el, midi);
      keyElByMidi.set(midi, el);
    });

    for (const midi of range.all) {
      if (!Core.isBlack(midi)) continue;
      const prevWi = whiteIndexByMidi.get(midi - 1);
      if (prevWi === undefined) continue;
      const el = document.createElement("div");
      el.className = "black-key";
      el.dataset.midi = midi;
      el.style.left = ((prevWi + 1) / range.whiteCount) * 100 + "%";
      el.style.width = (0.62 * 100) / range.whiteCount + "%";
      el.innerHTML =
        '<span class="key-note"></span><span class="key-label"></span>';
      pianoKeys.appendChild(el);
      attachKeyEvents(el, midi);
      keyElByMidi.set(midi, el);
    }

    refreshLabels();
    $("rangeReadout").textContent =
      Core.midiToName(range.start) + "–" + Core.midiToName(range.end);
    // Restore visual state after rebuild (held keys / wait targets)
    for (const midi of sounding.keys()) {
      const el = keyElByMidi.get(midi);
      if (el) el.classList.add("pressed");
    }
    if (state.waiting) applyTargetClasses(state.waiting.group);
    buildHelp();
  }

  function refreshLabels() {
    for (const [midi, el] of keyElByMidi) {
      const label = Core.labelForMidi(state.map, midi);
      const labelEl = el.querySelector(".key-label");
      const noteEl = el.querySelector(".key-note");
      labelEl.textContent = label == null ? "·" : label;
      labelEl.classList.toggle("unmapped", label == null);
      noteEl.textContent = Core.midiToName(midi);
      noteEl.classList.toggle("unmapped", label == null);
    }
  }

  function buildHelp() {
    const start = state.range.start;
    const vpMap = Core.buildVirtualPianoMap(start, Math.min(state.range.end, start + 35));
    const dawMap = Core.buildDawMap(start);
    const seq = (map, count) => {
      const out = [];
      for (let m = start; m < start + count && m <= PIANO_MAX; m++) {
        const l = Core.labelForMidi(map, m);
        out.push(l == null ? "·" : l);
      }
      return out.join(" ");
    };
    const vpLine =
      '<p class="' + (state.layout === "vp" ? "active-line" : "") + '"><strong>VirtualPiano</strong> from ' +
      Core.midiToName(start) + ': <code>' + seq(vpMap, 36) + "</code> (black key = Shift + key on its left)</p>";
    const dawLine =
      '<p class="' + (state.layout === "daw" ? "active-line" : "") + '"><strong>DAW / VMPK</strong> from ' +
      Core.midiToName(start) + ': <code>' + seq(dawMap, 29) + "</code></p>";
    $("keyHelp").innerHTML = state.layout === "vp" ? vpLine + dawLine : dawLine + vpLine;
  }
  const PIANO_MAX = Core.PIANO_HIGH;

  function syncToolbar() {
    document.querySelectorAll("[data-octaves]").forEach((b) => {
      b.classList.toggle("active", parseInt(b.dataset.octaves, 10) === state.octaves);
    });
    document.querySelectorAll("[data-layout]").forEach((b) => {
      b.classList.toggle("active", b.dataset.layout === state.layout);
    });
  }

  function setOctaves(n) {
    state.octaves = n;
    state.startMidi = Core.clampStart(state.startMidi, n);
    buildPiano();
    syncToolbar();
  }
  function setLayout(layout) {
    state.layout = layout;
    buildPiano();
    syncToolbar();
  }
  function shiftOctave(dir) {
    const ns = Core.clampStart(state.startMidi + dir * 12, state.octaves);
    if (ns === state.startMidi) {
      setSamplerStatus(dir < 0 ? "Already at the lowest octave" : "Already at the highest octave", false);
      return;
    }
    state.startMidi = ns;
    buildPiano();
    if (state.waiting) updateWaitPrompt();
  }

  /* ---------------- Audio (Tone.js) ---------------- */

  const SALAMANDER_BASE = "https://tonejs.github.io/audio/salamander/";
  const SALAMANDER_URLS = (() => {
    const urls = { A0: "A0.mp3" };
    for (let o = 1; o <= 7; o++) {
      urls["C" + o] = "C" + o + ".mp3";
      urls["D#" + o] = "Ds" + o + ".mp3";
      urls["F#" + o] = "Fs" + o + ".mp3";
      urls["A" + o] = "A" + o + ".mp3";
    }
    urls.C8 = "C8.mp3";
    return urls;
  })();

  let audioStarted = false;
  let instrument = null;
  let samplerReady = false;

  function ensureAudio() {
    if (typeof window.Tone === "undefined") {
      setSamplerStatus("Tone.js CDN not loaded — no sound. Check connection & reload.", false);
      return;
    }
    if (audioStarted) {
      try {
        const c = Tone.getContext ? Tone.getContext() : Tone.context;
        if (c && c.state === "suspended") c.resume().catch(() => {});
      } catch (_) {}
      return;
    }
    audioStarted = true;
    try {
      const p = Tone.start();
      if (p && p.catch) p.catch(() => {});
    } catch (_) {}
    // Synth first so keys always respond instantly; sampler replaces it when loaded.
    const synth = new Tone.PolySynth(Tone.Synth, {
      oscillator: { type: "triangle" },
      envelope: { attack: 0.004, decay: 0.35, sustain: 0.2, release: 1.1 },
    }).toDestination();
    synth.volume.value = -7;
    instrument = synth;
    setSamplerStatus("Loading Salamander Grand samples… (synth plays meanwhile)", false);

    const sampler = new Tone.Sampler({
      urls: SALAMANDER_URLS,
      release: 1,
      baseUrl: SALAMANDER_BASE,
    }).toDestination();
    sampler.volume.value = -3;
    const slowTimer = setTimeout(() => {
      if (!samplerReady) setSamplerStatus("Samples still loading — synth fallback is playing", false);
    }, 9000);
    Tone.loaded()
      .then(() => {
        samplerReady = true;
        clearTimeout(slowTimer);
        instrument = sampler;
        setSamplerStatus("🎹 Salamander Grand Piano ready", true);
      })
      .catch(() => {
        clearTimeout(slowTimer);
        setSamplerStatus("Sample load failed — synth fallback active", false);
      });
    applyVolume();
  }

  function applyVolume() {
    if (typeof window.Tone === "undefined") return;
    try {
      const v = Math.max(0.001, parseFloat(volRange.value) / 100);
      Tone.Destination.volume.value = Tone.gainToDb(v);
    } catch (_) {}
  }

  /* ---------------- Note on/off (deep ref-counted) ---------------- */

  function pressNote(midi, vel, fromSong) {
    const entry = sounding.get(midi);
    if (!entry) {
      if (instrument) {
        try {
          instrument.triggerAttack(Core.midiToName(midi), Tone.now(), vel == null ? 0.8 : vel);
        } catch (_) {}
      }
      sounding.set(midi, { inst: instrument, count: 1 });
    } else {
      entry.count++;
    }
    const el = keyElByMidi.get(midi);
    if (el) el.classList.add("pressed");
    if (state.waiting && !fromSong) handleWaitPress(midi);
  }

  function releaseNote(midi) {
    const entry = sounding.get(midi);
    if (!entry) return;
    entry.count--;
    if (entry.count <= 0) {
      sounding.delete(midi);
      if (entry.inst) {
        try {
          entry.inst.triggerRelease(Core.midiToName(midi), Tone.now());
        } catch (_) {}
      }
      const el = keyElByMidi.get(midi);
      if (el) el.classList.remove("pressed");
    }
  }

  function releaseAllSounding() {
    for (const midi of Array.from(sounding.keys())) {
      const entry = sounding.get(midi);
      if (entry && entry.inst) {
        try {
          entry.inst.triggerRelease(Core.midiToName(midi), Tone.now());
        } catch (_) {}
      }
    }
    sounding.clear();
    downKeysByCode.clear();
    pointerHeld.clear();
    document.querySelectorAll(".piano-keys .pressed").forEach((el) => el.classList.remove("pressed"));
  }

  function attachKeyEvents(el, midi) {
    el.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      ensureAudio();
      try { el.setPointerCapture(e.pointerId); } catch (_) {}
      pointerHeld.set(e.pointerId, midi);
      pressNote(midi, 0.85, false);
    });
    const release = (e) => {
      if (pointerHeld.get(e.pointerId) === midi) {
        pointerHeld.delete(e.pointerId);
        releaseNote(midi);
      }
    };
    el.addEventListener("pointerup", release);
    el.addEventListener("pointercancel", release);
    el.addEventListener("lostpointercapture", (e) => {
      if (pointerHeld.get(e.pointerId) === midi) {
        pointerHeld.delete(e.pointerId);
        releaseNote(midi);
      }
    });
    el.addEventListener("contextmenu", (e) => e.preventDefault());
  }

  /* ---------------- Song loading ---------------- */

  let uploadedSong = null; // {title, notes}
  let uploadedOption = null;

  function setUploadedSong(title, notes) {
    uploadedSong = { title, notes };
    if (!uploadedOption) {
      uploadedOption = document.createElement("option");
      uploadedOption.value = "__uploaded";
      songSelect.appendChild(uploadedOption);
    }
    uploadedOption.textContent = "♪ " + title + " (loaded)";
    songSelect.value = "__uploaded";
  }

  function loadSong(title, rawNotes) {
    const notes = rawNotes
      .slice()
      .sort((a, b) => a.start - b.start || a.midi - b.midi)
      .map((n, i) => ({ midi: n.midi, start: n.start, dur: Math.max(0.08, n.dur), vel: n.vel == null ? 0.8 : n.vel, _idx: i }));
    const span = Core.songSpan(notes);
    if (!span) {
      setWaitStatus("That song has no playable notes.", true);
      return false;
    }
    stopPlayback();
    state.song = {
      title,
      notes,
      duration: span.duration,
      groups: Core.groupNotes(notes),
      span,
    };
    state.nextGroupIdx = 0;
    // Auto-fit display to the song (never smaller than the user's choice)
    const fit = Core.fitRange(span.min, span.max, state.octaves);
    if (fit.octaves !== state.octaves || fit.start !== state.startMidi) {
      state.octaves = fit.octaves;
      state.startMidi = fit.start;
      buildPiano();
      syncToolbar();
    }
    nowPlaying.textContent =
      "♪ " + title + " — " + notes.length + " notes · " + span.duration.toFixed(1) +
      "s · " + Core.midiToName(span.min) + "–" + Core.midiToName(span.max) +
      " · press Play" + (state.waitMode ? " (Wait Mode on: press each shown key)" : "");
    setWaitStatus("");
    return true;
  }

  function stopPlayback() {
    state.playing = false;
    releaseSongSounding();
    clearTargets();
    state.waiting = null;
    state.songTime = 0;
    triggered = new Set();
    state.nextGroupIdx = 0;
    state.errors = 0;
    btnPlay.textContent = "▶ Play";
    progressBar.style.width = "0%";
  }

  function releaseSongSounding() {
    if (!state.song) { songSounding.clear(); return; }
    for (const idx of Array.from(songSounding)) {
      releaseNote(state.song.notes[idx].midi);
      triggered.delete(idx); // allow re-trigger on resume if still in window
      songSounding.delete(idx);
    }
  }

  function togglePlay() {
    if (!state.song) {
      setWaitStatus("Load a demo, .mid or text sheet first — or just type to play freely.", true);
      return;
    }
    ensureAudio();
    if (state.playing) {
      state.playing = false;
      releaseSongSounding();
      btnPlay.textContent = "▶ Play";
      return;
    }
    if (state.songTime >= state.song.duration - 1e-9) {
      state.songTime = 0;
      triggered = new Set();
      state.nextGroupIdx = 0;
      state.waiting = null;
      clearTargets();
    }
    if (state.waitMode && !state.waiting) syncWaitPointer();
    state.playing = true;
    btnPlay.textContent = "⏸ Pause";
  }

  function syncWaitPointer() {
    if (!state.song) return;
    const gi = state.song.groups.findIndex((g) => g.start >= state.songTime - 0.001);
    state.nextGroupIdx = gi === -1 ? state.song.groups.length : gi;
  }

  /* ---------------- Wait Mode ---------------- */

  function clearTargets() {
    document.querySelectorAll(".piano-keys .target").forEach((el) => el.classList.remove("target"));
  }
  function applyTargetClasses(group) {
    clearTargets();
    for (const n of group.notes) {
      const el = keyElByMidi.get(n.midi);
      if (el) el.classList.add("target");
    }
  }
  function frameMidi(midi) {
    if (!state.range) return;
    if (midi >= state.range.start && midi <= state.range.end) return;
    const ns = Core.clampStart(Math.floor(midi / 12) * 12, state.octaves);
    if (ns !== state.startMidi) {
      state.startMidi = ns;
      buildPiano(); // re-applies target classes via state.waiting (set by caller order below)
    }
  }
  function updateWaitPrompt() {
    if (!state.waiting) return;
    const notes = state.waiting.group.notes;
    const labels = notes.map((n) => {
      const l = Core.labelForMidi(state.map, n.midi);
      return "[" + (l == null ? Core.midiToName(n.midi) : l) + "] " + Core.midiToName(n.midi);
    });
    setWaitStatus("Your turn — press " + labels.join("  +  ") + (state.errors ? "  · mistakes: " + state.errors : ""));
  }
  function startWait(group, groupIdx) {
    state.waiting = {
      group,
      groupIdx,
      satisfied: new Set(),
      idxSet: new Set(group.notes.map((n) => n._idx)),
    };
    // Auto-frame first (buildPiano re-applies targets when state.waiting is set)
    frameMidi(group.notes[0].midi);
    applyTargetClasses(group);
    updateWaitPrompt();
  }
  function handleWaitPress(midi) {
    const w = state.waiting;
    if (!w) return;
    const groupMidis = new Set(w.group.notes.map((n) => n.midi));
    if (groupMidis.has(midi)) {
      w.satisfied.add(midi);
      if (w.satisfied.size >= groupMidis.size) {
        completeWait();
      } else {
        updateWaitPrompt();
      }
    } else {
      state.errors++;
      const el = keyElByMidi.get(midi);
      if (el) {
        el.classList.add("wrong");
        setTimeout(() => el.classList.remove("wrong"), 280);
      }
      setWaitStatus("✗ That wasn't it (mistake " + state.errors + ") — " +
        (waitStatus.textContent.replace(/^✗.*— /, "") || "keep trying"), true);
      // Re-show the prompt after a beat
      setTimeout(() => { if (state.waiting) updateWaitPrompt(); }, 900);
    }
  }
  function completeWait() {
    const w = state.waiting;
    if (!w) return;
    for (const n of w.group.notes) triggered.add(n._idx);
    clearTargets();
    state.waiting = null;
    state.nextGroupIdx = w.groupIdx + 1;
    state.songTime = w.group.start; // resume clock from the group
    setWaitStatus("");
  }

  /* ---------------- Playback clock + falling canvas ---------------- */

  let lastTs = 0;
  function tick(ts) {
    requestAnimationFrame(tick);
    const dt = Math.min(0.1, lastTs ? (ts - lastTs) / 1000 : 0);
    lastTs = ts;

    if (state.playing && state.song && !state.waiting) {
      state.songTime += dt * state.speed;
      // Wait Mode gate
      if (state.waitMode && state.nextGroupIdx < state.song.groups.length) {
        const g = state.song.groups[state.nextGroupIdx];
        if (state.songTime >= g.start) {
          state.songTime = g.start;
          startWait(g, state.nextGroupIdx);
        }
      }
      if (!state.waiting) {
        const t = state.songTime;
        for (const n of state.song.notes) {
          if (n.start <= t && !triggered.has(n._idx)) {
            triggered.add(n._idx);
            if (t < n.start + n.dur) {
              pressNote(n.midi, n.vel, true);
              songSounding.add(n._idx);
            }
          }
        }
        for (const idx of Array.from(songSounding)) {
          const n = state.song.notes[idx];
          if (t >= n.start + n.dur) {
            releaseNote(n.midi);
            songSounding.delete(idx);
          }
        }
        if (t >= state.song.duration) {
          state.playing = false;
          releaseSongSounding();
          btnPlay.textContent = "▶ Play";
          setWaitStatus("Finished — press Play to hear it again.");
        }
      }
    }
    if (state.song && state.song.duration > 0) {
      progressBar.style.width = Math.min(100, (state.songTime / state.song.duration) * 100) + "%";
    }
    draw();
  }

  function laneFor(midi) {
    const range = state.range;
    const cssW = canvas.clientWidth;
    if (!cssW || !range) return null;
    const whiteW = cssW / range.whiteCount;
    if (!Core.isBlack(midi)) {
      const wi = whiteIndexByMidi.get(midi);
      if (wi === undefined) return null;
      return { x: wi * whiteW + 1, w: whiteW - 2 };
    }
    const prevWi = whiteIndexByMidi.get(midi - 1);
    if (prevWi === undefined) return null;
    const bw = whiteW * 0.62;
    return { x: (prevWi + 1) * whiteW - bw / 2 + 1, w: bw - 2 };
  }

  function roundRectPath(x, y, w, h, r) {
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, w, h, r);
    else ctx.rect(x, y, w, h);
  }

  function draw() {
    const cssW = canvas.clientWidth;
    const cssH = canvas.clientHeight;
    if (!cssW || !cssH || !state.range) return;
    const dpr = window.devicePixelRatio || 1;
    const targetW = Math.round(cssW * dpr);
    const targetH = Math.round(cssH * dpr);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cssW, cssH);

    // Lane lines
    const whiteW = cssW / state.range.whiteCount;
    ctx.strokeStyle = "rgba(255,255,255,0.055)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let i = 1; i < state.range.whiteCount; i++) {
      const x = Math.round(i * whiteW) + 0.5;
      ctx.moveTo(x, 0);
      ctx.lineTo(x, cssH);
    }
    ctx.stroke();

    const hitY = cssH - 10;
    ctx.strokeStyle = state.waiting ? "rgba(52,211,153,0.9)" : "rgba(255,255,255,0.22)";
    ctx.lineWidth = state.waiting ? 2 : 1;
    ctx.beginPath();
    ctx.moveTo(0, hitY);
    ctx.lineTo(cssW, hitY);
    ctx.stroke();

    if (!state.song) {
      ctx.fillStyle = "rgba(152,162,189,0.85)";
      ctx.font = "600 14px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Load a demo, .mid file or text sheet — falling notes appear here", cssW / 2, cssH / 2);
      return;
    }

    const pxPerSec = (cssH - 24) / LOOKAHEAD_SEC;
    const t = state.songTime;
    const pulse = 0.75 + 0.25 * Math.sin(performance.now() / 160);

    for (const n of state.song.notes) {
      if (n.start + n.dur < t - 0.05) continue;
      if (n.start > t + LOOKAHEAD_SEC + 0.3) continue;
      const lane = laneFor(n.midi);
      if (!lane || lane.w < 4) continue;
      const yBottom = hitY - (n.start - t) * pxPerSec;
      const h = Math.max(16, n.dur * pxPerSec);
      const yTop = yBottom - h;
      const isTarget = !!(state.waiting && state.waiting.idxSet.has(n._idx));
      const passed = triggered.has(n._idx) && !isTarget;

      ctx.save();
      ctx.globalAlpha = passed ? 0.45 : isTarget ? pulse : 1;
      const grad = ctx.createLinearGradient(0, yTop, 0, yBottom);
      if (Core.isBlack(n.midi)) {
        grad.addColorStop(0, "#a78bff");
        grad.addColorStop(1, "#7b61ff");
      } else {
        grad.addColorStop(0, "#6db5ff");
        grad.addColorStop(1, "#4da3ff");
      }
      ctx.fillStyle = grad;
      roundRectPath(lane.x, yTop, lane.w, h, 5);
      ctx.fill();
      if (isTarget) {
        ctx.strokeStyle = "#34d399";
        ctx.lineWidth = 2.5;
        ctx.stroke();
      }

      // Bold computer-key label inside the block (note name if unmapped)
      const label = Core.labelForMidi(state.map, n.midi);
      const text = label == null ? Core.midiToName(n.midi) : label;
      const fontSize = Math.max(9, Math.min(22, h * 0.55, lane.w * 0.95));
      ctx.font = "800 " + fontSize + "px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      ctx.fillStyle = label == null ? "rgba(255,255,255,0.65)" : "#ffffff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.shadowColor = "rgba(0,0,0,0.45)";
      ctx.shadowBlur = 3;
      ctx.fillText(text, lane.x + lane.w / 2, yTop + h / 2 + 1, Math.max(8, lane.w - 3));
      ctx.restore();
    }
  }

  /* ---------------- Computer keyboard ---------------- */

  function isTypingTarget(el) {
    if (!el) return false;
    const tag = el.tagName;
    return tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT" || el.isContentEditable;
  }

  window.addEventListener("keydown", (e) => {
    if (e.repeat) return;
    if (isTypingTarget(e.target)) return;
    if (e.code === "ArrowLeft") { e.preventDefault(); shiftOctave(-1); return; }
    if (e.code === "ArrowRight") { e.preventDefault(); shiftOctave(1); return; }
    if (e.code === "Space" && (e.target === document.body || e.target === document.documentElement)) {
      e.preventDefault();
      togglePlay();
      return;
    }
    if (!state.map) return;
    const midi = Core.lookupMidi(
      state.map,
      e.code,
      Core.effectiveShift(e.code, e.key, e.shiftKey)
    );
    if (midi == null) return;
    ensureAudio();
    downKeysByCode.set(e.code, midi);
    pressNote(midi, 0.8, false);
  });

  window.addEventListener("keyup", (e) => {
    const midi = downKeysByCode.get(e.code);
    if (midi != null) {
      downKeysByCode.delete(e.code);
      releaseNote(midi);
    }
  });

  window.addEventListener("blur", () => {
    for (const midi of Array.from(downKeysByCode.values())) releaseNote(midi);
    downKeysByCode.clear();
  });

  /* ---------------- Controls wiring ---------------- */

  document.querySelectorAll("[data-octaves]").forEach((btn) => {
    btn.addEventListener("click", () => setOctaves(parseInt(btn.dataset.octaves, 10)));
  });
  document.querySelectorAll("[data-layout]").forEach((btn) => {
    btn.addEventListener("click", () => setLayout(btn.dataset.layout));
  });
  $("btnOctDown").addEventListener("click", () => shiftOctave(-1));
  $("btnOctUp").addEventListener("click", () => shiftOctave(1));
  btnPlay.addEventListener("click", togglePlay);
  $("btnStop").addEventListener("click", () => { stopPlayback(); setWaitStatus(""); });

  speedRange.addEventListener("input", () => {
    state.speed = parseFloat(speedRange.value);
    speedOut.textContent = (Math.round(state.speed * 100) / 100).toString().replace(/\.?0+$/, "") + "×";
  });
  volRange.addEventListener("input", applyVolume);

  const btnWait = $("btnWait");
  btnWait.addEventListener("click", () => {
    state.waitMode = !state.waitMode;
    btnWait.setAttribute("aria-pressed", String(state.waitMode));
    btnWait.textContent = "Wait Mode: " + (state.waitMode ? "On" : "Off");
    if (state.waitMode) {
      if (state.song) {
        releaseSongSounding();
        syncWaitPointer();
        setWaitStatus("Wait Mode on — press Play, then press each shown key as it reaches the line.");
      }
    } else if (state.waiting) {
      // Let the frozen group play itself out
      for (const n of state.waiting.group.notes) triggered.delete(n._idx);
      const gi = state.waiting.groupIdx;
      state.waiting = null;
      state.nextGroupIdx = gi + 1;
      clearTargets();
      setWaitStatus("");
    }
  });

  songSelect.addEventListener("change", () => {
    const v = songSelect.value;
    if (!v) return;
    if (v === "__uploaded" && uploadedSong) {
      loadSong(uploadedSong.title, uploadedSong.notes);
      return;
    }
    const demo = Core.DEMO_SONGS.find((s) => s.id === v);
    if (demo) loadSong(demo.title, Core.beatsToSeconds(demo.notes, 0.5));
  });

  $("midiFile").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = ""; // allow re-picking the same file later
    if (!file) return;
    setWaitStatus("Loading MIDI file…");
    let Midi = null;
    const urls = [
      "https://cdn.jsdelivr.net/npm/@tonejs/midi@2.0.28/+esm",
      "https://unpkg.com/@tonejs/midi@2.0.28/+esm",
    ];
    for (const u of urls) {
      try {
        Midi = (await import(/* @vite-ignore */ u)).Midi;
        if (Midi) break;
      } catch (_) {}
    }
    if (!Midi) {
      setWaitStatus("Could not load the MIDI parser from CDN (needs internet once). Demo songs & text sheets still work.", true);
      return;
    }
    try {
      const buf = await file.arrayBuffer();
      const parsed = new Midi(buf);
      const notes = [];
      for (const track of parsed.tracks) {
        for (const n of track.notes) {
          notes.push({ midi: n.midi, start: n.time, dur: Math.max(0.08, n.duration), vel: n.velocity || 0.8 });
        }
      }
      if (!notes.length) {
        setWaitStatus("No notes found in that MIDI file.", true);
        return;
      }
      setUploadedSong(file.name, notes);
      loadSong(file.name, notes);
    } catch (err) {
      setWaitStatus("Could not read that .mid file: " + (err && err.message ? err.message : err), true);
    }
  });

  const sheetPanel = $("sheetPanel");
  const btnSheetPanel = $("btnSheetPanel");
  btnSheetPanel.addEventListener("click", () => {
    const open = sheetPanel.hidden;
    sheetPanel.hidden = !open;
    btnSheetPanel.setAttribute("aria-expanded", String(open));
    if (open) $("sheetText").focus();
  });
  $("btnExampleSheet").addEventListener("click", () => {
    $("sheetText").value = "1 1 5 5 6 6 5 - 4 4 3 3 2 2 1 - [13] [13]";
    $("sheetText").focus();
  });
  $("btnLoadSheet").addEventListener("click", () => {
    const anchor = parseInt($("sheetAnchor").value, 10);
    const parsed = Core.parseTextSheet($("sheetText").value, anchor);
    if (!parsed.notes.length) {
      setWaitStatus("No playable notes in that sheet — check the example format.", true);
      return;
    }
    const secs = Core.beatsToSeconds(parsed.notes, 0.5);
    setUploadedSong("Text sheet", secs);
    if (loadSong("Text sheet", secs) && parsed.unmapped > 0) {
      setWaitStatus(parsed.unmapped + " character(s) had no key in range and were skipped.", true);
    }
  });

  /* ---------------- Init ---------------- */

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Choose a demo song…";
  songSelect.appendChild(placeholder);
  for (const demo of Core.DEMO_SONGS) {
    const opt = document.createElement("option");
    opt.value = demo.id;
    opt.textContent = demo.title;
    songSelect.appendChild(opt);
  }

  buildPiano();
  syncToolbar();
  requestAnimationFrame(tick);
})();
