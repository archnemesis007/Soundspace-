(() => {
  "use strict";

  const EQ_FREQS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
  const EQ_LABELS = ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"];

  // Tuned primarily for Motorola Edge 60 Fusion dual stereo speakers
  const PRESETS = {
    movie: {
      eq: [-1, 2, 3.5, 1.5, 0.5, 1.5, 2, 2.5, 2.5, 1.5],
      width: 0.7,
      reverb: 0.28,
      bass: 3.5,
    },
    music: {
      eq: [-1, 1.5, 2, 0.5, 0, 0.5, 1, 2, 2.5, 2],
      width: 0.6,
      reverb: 0.16,
      bass: 2.5,
    },
    game: {
      eq: [-2, 0, 1, 0, 1, 2.5, 3, 3.5, 3, 2],
      width: 0.85,
      reverb: 0.2,
      bass: 1.5,
    },
    voice: {
      eq: [-5, -4, -3, -1, 2, 3.5, 3.5, 2, 0.5, -1],
      width: 0.25,
      reverb: 0.08,
      bass: -2,
    },
    flat: {
      eq: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
      width: 0.5,
      reverb: 0,
      bass: 0,
    },
  };

  // DOM refs
  const $ = (id) => document.getElementById(id);
  const audioEl = $("audioEl");
  const canvas = $("visualizer");
  const ctx2d = canvas.getContext("2d");
  const statusPill = $("statusPill");
  const trackName = $("trackName");
  const btnDemo = $("btnDemo");
  const btnStop = $("btnStop");
  const audioFile = $("audioFile");
  const btnBypass = $("btnBypass");
  const btnResetEq = $("btnResetEq");
  const modeHint = $("modeHint");
  const testStatus = $("testStatus");
  const btnOrbit = $("btnOrbit");
  const btnTestStop = $("btnTestStop");

  const ctrlVolume = $("ctrlVolume");
  const ctrlWidth = $("ctrlWidth");
  const ctrlReverb = $("ctrlReverb");
  const ctrlBass = $("ctrlBass");

  const outVolume = $("outVolume");
  const outWidth = $("outWidth");
  const outReverb = $("outReverb");
  const outBass = $("outBass");

  // Audio state
  let audioCtx = null;
  let mediaSrc = null;
  let inputBus = null;
  let dryGain = null;
  let wetGain = null;
  let convolver = null;
  let bassFilter = null;
  let eqFilters = [];
  let limiter = null;
  let masterGain = null;
  let analyser = null;
  let widenerSplitter = null;
  let widenerMerger = null;
  let midL = null;
  let midR = null;
  let sideL = null;
  let sideR = null;
  let bypassDry = null;
  let bypassWet = null;

  let currentMode = "speakers"; // "speakers" | "headphones"
  let currentPreset = "movie";
  let bypassed = false;
  let demoTimer = null;
  let demoNodes = [];
  let testNodes = [];
  let orbitFrame = null;
  let vizFrame = null;
  let currentFileUrl = null;
  let playingDemo = false;

  // Build EQ UI
  const eqContainer = $("eqBands");
  const eqSliders = [];
  const eqOutputs = [];

  EQ_FREQS.forEach((freq, i) => {
    const band = document.createElement("div");
    band.className = "eq-band";

    const val = document.createElement("span");
    val.className = "eq-val";
    val.textContent = "0";

    const wrap = document.createElement("div");
    wrap.className = "eq-slider-wrap";

    const slider = document.createElement("input");
    slider.type = "range";
    slider.min = "-10";
    slider.max = "10";
    slider.step = "0.5";
    slider.value = "0";
    slider.className = "eq-slider";
    slider.setAttribute("aria-label", `${EQ_LABELS[i]} Hz`);

    slider.addEventListener("input", () => {
      const db = parseFloat(slider.value);
      val.textContent = db > 0 ? `+${db}` : `${db}`;
      if (eqFilters[i]) {
        eqFilters[i].gain.setTargetAtTime(db, audioCtx.currentTime, 0.02);
      }
      clearActivePresetHighlight();
    });

    const label = document.createElement("span");
    label.className = "eq-freq";
    label.textContent = EQ_LABELS[i];

    wrap.appendChild(slider);
    band.append(val, wrap, label);
    eqContainer.appendChild(band);

    eqSliders.push(slider);
    eqOutputs.push(val);
  });

  function clearActivePresetHighlight() {
    document.querySelectorAll(".preset-btn").forEach((b) => b.classList.remove("active"));
  }

  function createImpulseResponse(ctx, seconds = 1.6, decay = 2.4) {
    const length = Math.floor(ctx.sampleRate * seconds);
    const impulse = ctx.createBuffer(2, length, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const data = impulse.getChannelData(ch);
      for (let i = 0; i < length; i++) {
        const env = Math.pow(1 - i / length, decay);
        data[i] = (Math.random() * 2 - 1) * env;
      }
    }
    return impulse;
  }

  function ensureAudio() {
    if (!audioCtx) {
      const AudioContextCls = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AudioContextCls();

      inputBus = audioCtx.createGain();

      // Bypass path
      bypassDry = audioCtx.createGain();
      bypassWet = audioCtx.createGain();
      bypassDry.gain.value = 0;
      bypassWet.gain.value = 1;

      // Safe bass shelf
      bassFilter = audioCtx.createBiquadFilter();
      bassFilter.type = "lowshelf";
      bassFilter.frequency.value = 110;

      // 10-band EQ
      eqFilters = EQ_FREQS.map((freq, idx) => {
        const f = audioCtx.createBiquadFilter();
        f.type = idx === 0 ? "lowshelf" : idx === EQ_FREQS.length - 1 ? "highshelf" : "peaking";
        f.frequency.value = freq;
        f.Q.value = 1.25;
        f.gain.value = parseFloat(eqSliders[idx].value) || 0;
        return f;
      });

      // Chain input -> bass -> EQ
      inputBus.connect(bypassDry);
      inputBus.connect(bassFilter);
      let chain = bassFilter;
      eqFilters.forEach((f) => {
        chain.connect(f);
        chain = f;
      });

      // Simple M/S-inspired stereo widener using splitter/merger
      widenerSplitter = audioCtx.createChannelSplitter(2);
      widenerMerger = audioCtx.createChannelMerger(2);
      midL = audioCtx.createGain();
      midR = audioCtx.createGain();
      sideL = audioCtx.createGain();
      sideR = audioCtx.createGain();

      chain.connect(widenerSplitter);
      widenerSplitter.connect(midL, 0);
      widenerSplitter.connect(sideL, 1);
      widenerSplitter.connect(midR, 1);
      widenerSplitter.connect(sideR, 0);

      midL.connect(widenerMerger, 0, 0);
      sideL.connect(widenerMerger, 0, 0);
      midR.connect(widenerMerger, 0, 1);
      sideR.connect(widenerMerger, 0, 1);

      // Room reverb (wet/dry)
      convolver = audioCtx.createConvolver();
      convolver.buffer = createImpulseResponse(audioCtx, 1.5, 2.5);
      dryGain = audioCtx.createGain();
      wetGain = audioCtx.createGain();

      widenerMerger.connect(dryGain);
      widenerMerger.connect(convolver);
      convolver.connect(wetGain);

      dryGain.connect(bypassWet);
      wetGain.connect(bypassWet);

      // Soft limiter to keep phone stereo speakers clean
      limiter = audioCtx.createDynamicsCompressor();
      limiter.threshold.value = -4;
      limiter.knee.value = 8;
      limiter.ratio.value = 6;
      limiter.attack.value = 0.004;
      limiter.release.value = 0.12;

      masterGain = audioCtx.createGain();
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.82;

      bypassDry.connect(limiter);
      bypassWet.connect(limiter);
      limiter.connect(masterGain);
      masterGain.connect(analyser);
      analyser.connect(audioCtx.destination);

      // Attach audio element source once
      mediaSrc = audioCtx.createMediaElementSource(audioEl);
      mediaSrc.connect(inputBus);

      applyControls();
      startVisualizer();
    }

    if (audioCtx.state === "suspended") {
      audioCtx.resume();
    }
  }

  function applyControls() {
    const vol = parseFloat(ctrlVolume.value);
    const width = parseFloat(ctrlWidth.value);
    const reverb = parseFloat(ctrlReverb.value);
    const bass = parseFloat(ctrlBass.value);

    outVolume.textContent = `${Math.round(vol * 100)}%`;
    outWidth.textContent = `${Math.round(width * 100)}%`;
    outReverb.textContent = `${Math.round(reverb * 100)}%`;
    outBass.textContent = `${bass > 0 ? "+" : ""}${bass} dB`;

    if (!audioCtx) return;
    const now = audioCtx.currentTime;

    masterGain.gain.setTargetAtTime(vol, now, 0.02);
    bassFilter.gain.setTargetAtTime(bass, now, 0.02);
    wetGain.gain.setTargetAtTime(reverb, now, 0.03);
    dryGain.gain.setTargetAtTime(1 - reverb * 0.35, now, 0.03);

    // Speakers mode keeps crossfeed positive & gentle; headphones allows wider spread
    const cross = currentMode === "speakers" ? (0.35 - width * 0.45) : (0.15 - width * 0.35);
    midL.gain.setTargetAtTime(1.0, now, 0.03);
    midR.gain.setTargetAtTime(1.0, now, 0.03);
    sideL.gain.setTargetAtTime(cross, now, 0.03);
    sideR.gain.setTargetAtTime(cross, now, 0.03);

    bypassDry.gain.setTargetAtTime(bypassed ? 1 : 0, now, 0.02);
    bypassWet.gain.setTargetAtTime(bypassed ? 0 : 1, now, 0.02);

    modeHint.textContent =
      currentMode === "speakers"
        ? "Stereo Speaker Widener + Limiter"
        : "Headphone Virtual Stage + Reverb";
  }

  function applyPreset(name) {
    const p = PRESETS[name];
    if (!p) return;
    currentPreset = name;
    document.querySelectorAll(".preset-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.preset === name);
    });
    p.eq.forEach((db, i) => {
      eqSliders[i].value = db;
      eqOutputs[i].textContent = db > 0 ? `+${db}` : `${db}`;
      if (eqFilters[i]) {
        eqFilters[i].gain.setTargetAtTime(db, audioCtx.currentTime, 0.02);
      }
    });
    ctrlWidth.value = p.width;
    ctrlReverb.value = p.reverb;
    ctrlBass.value = p.bass;
    applyControls();
  }

  function setStatus(text, live = false) {
    statusPill.textContent = text;
    statusPill.classList.toggle("live", live);
  }

  // Procedural spatial ambient demo (no copyrighted audio needed)
  function stopDemo() {
    playingDemo = false;
    if (demoTimer) {
      clearInterval(demoTimer);
      demoTimer = null;
    }
    demoNodes.forEach((n) => {
      try {
        if (n.stop) n.stop();
        if (n.disconnect) n.disconnect();
      } catch (_) {}
    });
    demoNodes = [];
  }

  function startDemo() {
    ensureAudio();
    stopAll();
    playingDemo = true;
    btnStop.disabled = false;
    trackName.textContent = "Playing built-in Spatial Ambient Demo (warm pad + orbiting ping).";
    setStatus("Demo Live", true);

    const now = audioCtx.currentTime;
    const chord = [130.81, 196.0, 246.94, 329.63]; // Cmaj7
    const padBus = audioCtx.createGain();
    padBus.gain.setValueAtTime(0.001, now);
    padBus.gain.exponentialRampToValueAtTime(0.22, now + 0.6);
    padBus.connect(inputBus);
    demoNodes.push(padBus);

    chord.forEach((freq, i) => {
      const osc = audioCtx.createOscillator();
      const filter = audioCtx.createBiquadFilter();
      const panner = audioCtx.createStereoPanner();
      osc.type = i % 2 === 0 ? "triangle" : "sine";
      osc.frequency.value = freq;
      filter.type = "lowpass";
      filter.frequency.value = 900 + i * 260;
      panner.pan.value = -0.65 + i * 0.43;

      osc.connect(filter);
      filter.connect(panner);
      panner.connect(padBus);
      osc.start();
      demoNodes.push(osc, filter, panner);
    });

    // Gentle moving spatial chime every 1.4s
    const notes = [523.25, 659.25, 783.99, 987.77, 659.25];
    let step = 0;
    const playPing = () => {
      if (!playingDemo || !audioCtx) return;
      const t = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      const p = audioCtx.createStereoPanner();
      osc.type = "sine";
      osc.frequency.value = notes[step % notes.length];
      p.pan.value = Math.sin(step * 1.15) * 0.9;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.18, t + 0.04);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.95);
      osc.connect(g);
      g.connect(p);
      p.connect(inputBus);
      osc.start(t);
      osc.stop(t + 1.0);
      step++;
    };
    playPing();
    demoTimer = setInterval(playPing, 1400);
  }

  function stopAll() {
    stopDemo();
    stopTest();
    audioEl.pause();
    btnStop.disabled = true;
    setStatus("Audio Idle", false);
  }

  // Test Lab
  function stopTest() {
    if (orbitFrame) {
      cancelAnimationFrame(orbitFrame);
      orbitFrame = null;
    }
    testNodes.forEach((n) => {
      try {
        if (n.stop) n.stop();
        if (n.disconnect) n.disconnect();
      } catch (_) {}
    });
    testNodes = [];
    document.querySelectorAll(".test-btn").forEach((b) => b.classList.remove("active"));
  }

  function playTestChannel(channel) {
    ensureAudio();
    stopTest();
    const now = audioCtx.currentTime;
    const btn = document.querySelector(`.test-btn[data-test="${channel}"]`);
    if (btn) btn.classList.add("active");

    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const pan = audioCtx.createStereoPanner();

    gain.gain.setValueAtTime(0.001, now);
    gain.gain.exponentialRampToValueAtTime(0.28, now + 0.04);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 1.25);

    if (channel === "left") {
      osc.type = "sine";
      osc.frequency.value = 520;
      pan.pan.value = -1;
      testStatus.textContent = "Testing Left Speaker (top earpiece in landscape)...";
    } else if (channel === "right") {
      osc.type = "sine";
      osc.frequency.value = 520;
      pan.pan.value = 1;
      testStatus.textContent = "Testing Right Speaker (bottom speaker in landscape)...";
    } else if (channel === "center") {
      osc.type = "triangle";
      osc.frequency.value = 440;
      pan.pan.value = 0;
      testStatus.textContent = "Testing Center Phantom Image (both speakers equal)...";
    } else if (channel === "sub") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(80, now);
      osc.frequency.exponentialRampToValueAtTime(220, now + 1.15);
      pan.pan.value = 0;
      testStatus.textContent = "Running safe phone speaker bass sweep (80 Hz → 220 Hz)...";
    } else if (channel === "sl") {
      osc.type = "triangle";
      osc.frequency.value = 392;
      pan.pan.value = -0.82;
      testStatus.textContent = "Testing Surround Left virtual cue...";
    } else if (channel === "sr") {
      osc.type = "triangle";
      osc.frequency.value = 392;
      pan.pan.value = 0.82;
      testStatus.textContent = "Testing Surround Right virtual cue...";
    }

    osc.connect(gain);
    gain.connect(pan);
    pan.connect(inputBus);
    osc.start(now);
    osc.stop(now + 1.3);
    testNodes.push(osc, gain, pan);

    setStatus("Test Tone", true);
    osc.onended = () => {
      if (btn) btn.classList.remove("active");
      setStatus(playingDemo || !audioEl.paused ? "Live" : "Audio Idle", playingDemo || !audioEl.paused);
    };
  }

  function runOrbit() {
    ensureAudio();
    stopTest();
    const start = performance.now();
    const duration = 5000;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const pan = audioCtx.createStereoPanner();
    osc.type = "triangle";
    osc.frequency.value = 440;
    gain.gain.value = 0.22;
    osc.connect(gain);
    gain.connect(pan);
    pan.connect(inputBus);
    osc.start();
    testNodes.push(osc, gain, pan);
    setStatus("360° Orbit", true);
    testStatus.textContent = "Orbiting tone moving Left → Center → Right → Back...";

    const tick = (t) => {
      const elapsed = t - start;
      if (elapsed >= duration) {
        stopTest();
        testStatus.textContent = "Orbit test complete.";
        setStatus(playingDemo || !audioEl.paused ? "Live" : "Audio Idle", playingDemo || !audioEl.paused);
        return;
      }
      const angle = (elapsed / duration) * Math.PI * 2;
      pan.pan.value = Math.sin(angle);
      osc.frequency.value = 360 + (Math.cos(angle) * 0.5 + 0.5) * 200;
      orbitFrame = requestAnimationFrame(tick);
    };
    orbitFrame = requestAnimationFrame(tick);
  }

  // Visualizer
  function startVisualizer() {
    if (vizFrame) return;
    const data = new Uint8Array(analyser.frequencyBinCount);
    const draw = () => {
      vizFrame = requestAnimationFrame(draw);
      const w = canvas.width;
      const h = canvas.height;
      ctx2d.clearRect(0, 0, w, h);

      analyser.getByteFrequencyData(data);
      const barCount = 48;
      const step = Math.floor(data.length / barCount);
      const gap = 4;
      const barW = (w - gap * (barCount + 1)) / barCount;

      const grad = ctx2d.createLinearGradient(0, h, 0, 0);
      grad.addColorStop(0, "#4da3ff");
      grad.addColorStop(0.6, "#7b61ff");
      grad.addColorStop(1, "#34d399");

      for (let i = 0; i < barCount; i++) {
        const v = data[i * step] / 255;
        const barH = Math.max(4, v * (h - 24));
        const x = gap + i * (barW + gap);
        const y = h - barH - 8;
        ctx2d.fillStyle = grad;
        ctx2d.beginPath();
        ctx2d.roundRect(x, y, barW, barH, 4);
        ctx2d.fill();
      }
    };
    draw();
  }

  // Event wiring
  btnDemo.addEventListener("click", startDemo);
  btnStop.addEventListener("click", () => {
    stopAll();
    trackName.textContent = "Playback stopped.";
  });

  audioFile.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    ensureAudio();
    stopDemo();
    stopTest();
    if (currentFileUrl) URL.revokeObjectURL(currentFileUrl);
    currentFileUrl = URL.createObjectURL(file);
    audioEl.src = currentFileUrl;
    audioEl.play().then(() => {
      btnStop.disabled = false;
      trackName.textContent = `Playing: ${file.name}`;
      setStatus("Playing File", true);
    }).catch(() => {
      trackName.textContent = `Loaded: ${file.name} (tap play if blocked).`;
    });
  });

  btnBypass.addEventListener("click", () => {
    bypassed = !bypassed;
    btnBypass.setAttribute("aria-pressed", String(bypassed));
    btnBypass.textContent = `Bypass: ${bypassed ? "On" : "Off"}`;
    applyControls();
  });

  btnResetEq.addEventListener("click", () => applyPreset("flat"));

  [ctrlVolume, ctrlWidth, ctrlReverb, ctrlBass].forEach((el) => {
    el.addEventListener("input", () => {
      ensureAudio();
      applyControls();
    });
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      ensureAudio();
      applyPreset(btn.dataset.preset);
    });
  });

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMode = btn.dataset.mode;
      document.querySelectorAll(".mode-btn").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      if (audioCtx) applyControls();
      else {
        modeHint.textContent =
          currentMode === "speakers"
            ? "Stereo Speaker Widener + Limiter"
            : "Headphone Virtual Stage + Reverb";
      }
    });
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.tab;
      document.querySelectorAll(".tab").forEach((t) => {
        const active = t === tab;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.hidden = panel.id !== `tab-${target}`;
      });
    });
  });

  document.querySelectorAll(".test-btn").forEach((btn) => {
    btn.addEventListener("click", () => playTestChannel(btn.dataset.test));
  });

  btnOrbit.addEventListener("click", runOrbit);
  btnTestStop.addEventListener("click", () => {
    stopTest();
    testStatus.textContent = "Test stopped.";
  });

  // Apply default preset values visually before audio context starts
  PRESETS[currentPreset].eq.forEach((db, i) => {
    eqSliders[i].value = db;
    eqOutputs[i].textContent = db > 0 ? `+${db}` : `${db}`;
  });
  ctrlWidth.value = PRESETS[currentPreset].width;
  ctrlReverb.value = PRESETS[currentPreset].reverb;
  ctrlBass.value = PRESETS[currentPreset].bass;
  applyControls();
})();
