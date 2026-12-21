#!/usr/bin/env python3
"""
Generate a 15-minute slow-paced mesmerizing Afrobeat soundtrack featuring:
  - Low upbeat Afrobeat percussion (warm kick, soft rimshot, gentle shaker)
  - Musical warm piano chords & melodic stabs
  - Soft tingling cowbell / neckband bells panning across the stereo field
  - Sharp, crisp flute melody gliding smoothly left <-> right
  - Dolby Atmos-inspired spatial stereo movement + warm reverb + soft limiter

Encoded directly to 160 kbps MP3 (~17.2 MB, safely under the 20 MB git limit)
at downloads/07_afrobeat_flute_15min.mp3. No raw WAV written.
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 900.0  # 15 minutes
TOTAL = int(SR * DURATION)
BPM = 92.0
BEAT = 60.0 / BPM
RNG = np.random.default_rng(9200)

N = {
    "A1": 55.00, "D2": 73.42, "E2": 82.41, "F2": 87.31, "G2": 98.00,
    "A2": 110.00, "B2": 123.47, "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "G3": 196.00,
    "A3": 220.00, "B3": 246.94, "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.00,
    "A4": 440.00, "B4": 493.88, "C5": 523.25, "D5": 587.33, "E5": 659.25, "G5": 783.99,
    "A5": 880.00, "B5": 987.77, "C6": 1046.50,
}

# Hypnotic Afrobeat minor progression: Am7 -> Fmaj7 -> Dm7 -> Em7
CHORDS = [
    ("A2", ["C4", "E4", "G4", "B3"]),
    ("F2", ["A3", "C4", "E4", "G4"]),
    ("D2", ["F3", "A3", "C4", "E4"]),
    ("E2", ["G3", "B3", "D4", "G4"]),
]

FLUTE_PHRASES = [
    [("E5", 0.75), ("G5", 0.5), ("A5", 1.25), ("G5", 0.5), ("E5", 1.0), (None, 1.0)],
    [("A5", 0.5), ("G5", 0.5), ("E5", 0.75), ("D5", 0.75), ("C5", 1.0), (None, 1.5)],
    [("C5", 0.5), ("D5", 0.5), ("E5", 1.0), ("G5", 0.75), ("E5", 0.75), ("D5", 1.0), (None, 1.0)],
    [("G5", 0.75), ("E5", 0.5), ("D5", 0.5), ("C5", 0.75), ("A4", 1.25), (None, 1.25)],
]


def add_stereo(L: np.ndarray, R: np.ndarray, mono: np.ndarray, start_s: float, p0: float, p1: float | None = None) -> None:
    idx = int(start_s * SR)
    if idx >= TOTAL:
        return
    end = min(TOTAL, idx + len(mono))
    seg = mono[: end - idx]
    if pan_same := (p1 is None or abs(p1 - p0) < 1e-3):
        ang = (np.clip(p0, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(ang)
        R[idx:end] += seg * np.sin(ang)
    else:
        p = np.linspace(np.clip(p0, -1.0, 1.0), np.clip(p1, -1.0, 1.0), len(seg), dtype=np.float32)
        ang = (p + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(ang)
        R[idx:end] += seg * np.sin(ang)


def synth_kick() -> np.ndarray:
    n = int(SR * 0.24)
    t = np.arange(n, dtype=np.float32) / SR
    f = 48.0 + 78.0 * np.exp(-t * 28.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 14.0)
    return (np.sin(phase) * env * 0.34).astype(np.float32)


def synth_rim() -> np.ndarray:
    n = int(SR * 0.06)
    t = np.arange(n, dtype=np.float32) / SR
    tone = np.sin(2 * np.pi * 880.0 * t) * np.exp(-t * 90.0)
    click = RNG.normal(0.0, 1.0, n).astype(np.float32) * np.exp(-t * 140.0) * 0.4
    return ((tone + click) * 0.14).astype(np.float32)


def synth_shaker() -> np.ndarray:
    n = int(SR * 0.075)
    t = np.arange(n, dtype=np.float32) / SR
    noise = RNG.normal(0.0, 1.0, n).astype(np.float32)
    sos = signal.butter(2, 5200.0 / (SR / 2), btype="highpass", output="sos")
    filt = signal.sosfilt(sos, noise).astype(np.float32)
    env = np.sin(np.pi * t / (n / SR)) ** 2
    return (filt * env * 0.07).astype(np.float32)


def synth_neckband_bell(pitch_mul: float = 1.0) -> np.ndarray:
    """Slight tingling metallic cow neckband bell."""
    n = int(SR * 0.42)
    t = np.arange(n, dtype=np.float32) / SR
    f = 1650.0 * pitch_mul
    # Inharmonic bell partials for authentic soft tinkle
    sig = (
        0.55 * np.sin(2 * np.pi * f * t) * np.exp(-t * 9.5)
        + 0.32 * np.sin(2 * np.pi * (f * 1.48) * t) * np.exp(-t * 12.0)
        + 0.18 * np.sin(2 * np.pi * (f * 2.13) * t) * np.exp(-t * 16.0)
    )
    return (sig * 0.075).astype(np.float32)


def synth_piano(freq: float, dur: float, vel: float = 0.7) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = 1.0 - np.exp(-t * 120.0)
    env = att * np.exp(-t * (1.2 + freq / 750.0))
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.38 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.9)
        + 0.15 * np.sin(2 * np.pi * freq * 3.003 * t) * np.exp(-t * 3.1)
    )
    return (sig * env * vel * 0.20).astype(np.float32)


def synth_sharp_flute(freq: float, dur: float, vel: float = 0.78) -> np.ndarray:
    """Crisp, bright, expressive flute tone."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = min(int(SR * 0.09), n // 3)
    rel = min(int(SR * 0.18), n // 2)
    env = np.ones(n, dtype=np.float32)
    if att > 0:
        env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    if rel > 0:
        env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))

    vib = 1.0 + 0.006 * np.clip((t - 0.15) / 0.35, 0.0, 1.0) * np.sin(2 * np.pi * 5.2 * t)
    phase = 2 * np.pi * np.cumsum(freq * vib) / SR
    tone = (
        0.95 * np.sin(phase)
        + 0.34 * np.sin(2.0 * phase)
        + 0.14 * np.sin(3.0 * phase)
    )
    noise = RNG.normal(0.0, 1.0, n).astype(np.float32)
    lo = max(400.0, freq * 0.9) / (SR / 2)
    hi = min(SR / 2 - 300.0, freq * 2.8) / (SR / 2)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    breath = signal.sosfilt(sos, noise).astype(np.float32) * 0.16
    return ((tone * 0.85 + breath) * env * vel * 0.18).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "07_afrobeat_flute_15min.mp3")

    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)

    kick = synth_kick()
    rim = synth_rim()
    shaker = synth_shaker()
    bell_hi = synth_neckband_bell(1.0)
    bell_lo = synth_neckband_bell(0.86)

    bar_len = BEAT * 4.0
    total_bars = int(DURATION / bar_len)
    print(f"Rendering {total_bars} bars ({DURATION/60:.1f} min) at {BPM:.0f} BPM...")

    for bar in range(total_bars):
        t0 = bar * bar_len
        if t0 >= DURATION - 3.0:
            break
        bass_n, chord = CHORDS[bar % len(CHORDS)]

        # 1. Slow mesmerizing Afrobeat kick (1, 2.5, 4)
        add_stereo(L, R, kick, t0 + 0.0 * BEAT, 0.0)
        add_stereo(L, R, kick, t0 + 1.5 * BEAT, 0.0)
        add_stereo(L, R, kick, t0 + 3.0 * BEAT, 0.0)

        # 2. Gentle rimshot & stereo shaker groove
        add_stereo(L, R, rim, t0 + 1.25 * BEAT, 0.35)
        add_stereo(L, R, rim, t0 + 2.75 * BEAT, -0.35)
        for s in range(8):
            pan = -0.65 if s % 2 == 0 else 0.65
            add_stereo(L, R, shaker, t0 + s * 0.5 * BEAT, pan)

        # 3. Slight tingling cow neckband bells gliding around listener
        bell_pan = float(np.sin(bar * 0.65) * 0.85)
        if bar % 2 == 0:
            add_stereo(L, R, bell_hi, t0 + 0.75 * BEAT, bell_pan)
            add_stereo(L, R, bell_lo, t0 + 2.25 * BEAT, -bell_pan)
        else:
            add_stereo(L, R, bell_lo, t0 + 1.75 * BEAT, -bell_pan)
            add_stereo(L, R, bell_hi, t0 + 3.5 * BEAT, bell_pan)

        # 4. Musical piano chords + warm bass
        add_stereo(L, R, synth_piano(N[bass_n], bar_len * 0.9, 0.68), t0, -0.18, 0.18)
        for i, note in enumerate(chord):
            p = -0.55 + (i / max(1, len(chord) - 1)) * 1.1
            add_stereo(L, R, synth_piano(N[note], 2.2, 0.52), t0 + 0.0 * BEAT + i * 0.03, p)
            if bar % 2 == 1:
                add_stereo(L, R, synth_piano(N[note], 1.4, 0.44), t0 + 2.5 * BEAT, -p * 0.8)

    # 5. Sharp flute melody entering after intro (bar 4)
    cursor = bar_len * 4.0
    p_idx = 0
    while cursor < DURATION - 8.0:
        phrase = FLUTE_PHRASES[p_idx % len(FLUTE_PHRASES)]
        p_idx += 1
        pan_start = float(np.sin(p_idx * 0.85) * 0.82)
        pan_end = -pan_start * 0.75
        for note, beats in phrase:
            dur = beats * BEAT
            if cursor >= DURATION - 6.0:
                break
            if note is not None:
                add_stereo(L, R, synth_sharp_flute(N[note], dur * 1.05, 0.78), cursor, pan_start, pan_end)
            cursor += dur
        cursor += BEAT * 1.5

    # 6. Spatial stereo reverb
    print("Applying spatial stereo reverb & encoding 160 kbps MP3...")
    taps_l = [(0.079, 0.25), (0.151, 0.18), (0.263, 0.12)]
    taps_r = [(0.097, 0.24), (0.173, 0.17), (0.281, 0.12)]
    rl = np.zeros_like(L)
    rr = np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.7 + R[:-d] * 0.3) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.7 + L[:-d] * 0.3) * g
    lp = signal.butter(2, 3600.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.92 + signal.sosfilt(lp, rl).astype(np.float32) * 0.30
    R = R * 0.92 + signal.sosfilt(lp, rr).astype(np.float32) * 0.30

    # Fade in (3s) & out (6s) + soft limiter + normalize
    fi, fo = int(3.0 * SR), int(6.0 * SR)
    L[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    L = np.tanh(L * 1.25)
    R = np.tanh(R * 1.25)
    peak = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    gain = 0.891 / peak
    L *= gain
    R *= gain

    pcm = np.empty(TOTAL * 2, dtype=np.int16)
    pcm[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(160)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    data = enc.encode(pcm.tobytes()) + enc.flush()
    with open(out_path, "wb") as f:
        f.write(data)

    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({DURATION/60:.1f} min, {mb:.2f} MB, 160 kbps MP3)")


if __name__ == "__main__":
    main()
