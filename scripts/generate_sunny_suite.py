#!/usr/bin/env python3
"""
Generate a warm, bright, cheerful, non-spooky 3-minute mini-suite with 4
clearly distinct sections, keys, rhythms, and instruments (zero dark drones,
zero eerie choir):
  downloads/10_sunny_courtyard_suite.mp3 (192 kbps MP3, ~4.1 MB)

Sections:
  1. Morning Prelude  (0:00-0:45, G major) - Acoustic pluck + warm piano melody
  2. Garden Breeze    (0:45-1:30, C major) - Bouncy marimba + bright flute dance
  3. Afternoon Stroll (1:30-2:15, D major) - Upbeat piano chords + light shaker
  4. Golden Sunset    (2:15-3:00, G major) - Peaceful warm closing cadence
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 180.0  # 3 minutes => ~4.12 MB at 192 kbps MP3
TOTAL = int(SR * DURATION)
RNG = np.random.default_rng(2027)


def add_stereo(L: np.ndarray, R: np.ndarray, mono: np.ndarray, start_s: float, p0: float, p1: float | None = None) -> None:
    idx = int(start_s * SR)
    if idx >= TOTAL:
        return
    end = min(TOTAL, idx + len(mono))
    seg = mono[: end - idx]
    if p1 is None or abs(p1 - p0) < 1e-3:
        ang = (np.clip(p0, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(ang)
        R[idx:end] += seg * np.sin(ang)
    else:
        p = np.linspace(np.clip(p0, -1.0, 1.0), np.clip(p1, -1.0, 1.0), len(seg), dtype=np.float32)
        ang = (p + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(ang)
        R[idx:end] += seg * np.sin(ang)


def bright_piano(freq: float, dur: float, vel: float = 0.7) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * (1.1 + freq / 700.0))
    s = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.42 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.9)
        + 0.16 * np.sin(2 * np.pi * freq * 3.002 * t) * np.exp(-t * 3.2)
        + 0.06 * np.sin(2 * np.pi * freq * 4.004 * t) * np.exp(-t * 4.8)
    )
    return (s * env * vel * 0.22).astype(np.float32)


def acoustic_pluck(freq: float, dur: float, vel: float = 0.65) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 240.0)) * np.exp(-t * (2.6 + freq / 500.0))
    s = (
        0.95 * np.sin(2 * np.pi * freq * t)
        + 0.45 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 4.5)
        + 0.20 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 7.5)
    )
    return (s * env * vel * 0.17).astype(np.float32)


def marimba(freq: float, dur: float = 0.55, vel: float = 0.68) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 320.0)) * np.exp(-t * 6.5)
    s = np.sin(2 * np.pi * freq * t) + 0.22 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t * 22.0)
    return (s * env * vel * 0.22).astype(np.float32)


def sunny_flute(freq: float, dur: float, vel: float = 0.72) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.08), n // 3), min(int(SR * 0.15), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.005 * np.clip((t - 0.1) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.0 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    s = 0.95 * np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    return (s * env * vel * 0.17).astype(np.float32)


def soft_shaker() -> np.ndarray:
    n = int(SR * 0.065)
    t = np.arange(n, dtype=np.float32) / SR
    sos = signal.butter(2, 5400.0 / (SR / 2), btype="highpass", output="sos")
    f = signal.sosfilt(sos, RNG.normal(0, 1, n).astype(np.float32)).astype(np.float32)
    return (f * (np.sin(np.pi * t / (n / SR)) ** 2) * 0.055).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "10_sunny_courtyard_suite.mp3")
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    shaker = soft_shaker()

    # ---- SECTION 1 (0:00 - 0:45): Morning Prelude in G major ----
    s1_chords = [
        [196.00, 246.94, 293.66, 392.00],  # G
        [164.81, 246.94, 329.63, 392.00],  # Em
        [130.81, 196.00, 261.63, 329.63],  # C
        [146.83, 220.00, 293.66, 369.99],  # D
    ]
    s1_mel = [587.33, 659.25, 783.99, 659.25, 587.33, 493.88, 523.25, 587.33]
    cur = 0.3
    for bar in range(12):
        ch = s1_chords[bar % 4]
        for i, f in enumerate(ch):
            add_stereo(L, R, acoustic_pluck(f, 2.2, 0.58), cur + i * 0.38, -0.65 + i * 0.42)
        if bar >= 2:
            m = s1_mel[(bar - 2) % len(s1_mel)]
            add_stereo(L, R, bright_piano(m, 2.6, 0.72), cur + 0.5, float(np.sin(bar * 0.7) * 0.65))
        cur += 3.6

    # ---- SECTION 2 (0:45 - 1:30): Garden Breeze in C major (bouncy marimba + flute) ----
    s2_marimba = [
        [261.63, 329.63, 392.00, 523.25, 392.00, 329.63],
        [220.00, 261.63, 329.63, 440.00, 329.63, 261.63],
        [174.61, 220.00, 261.63, 349.23, 261.63, 220.00],
        [196.00, 246.94, 293.66, 392.00, 293.66, 246.94],
    ]
    s2_flute = [
        [(659.25, 0.7), (783.99, 0.7), (1046.50, 1.2), (880.00, 0.6)],
        [(783.99, 0.7), (659.25, 0.7), (587.33, 1.2), (659.25, 0.6)],
        [(523.25, 0.7), (659.25, 0.7), (783.99, 1.2), (659.25, 0.6)],
        [(587.33, 0.7), (659.25, 0.7), (783.99, 1.2), (523.25, 0.6)],
    ]
    cur = 45.0
    for bar in range(14):
        pat = s2_marimba[bar % 4]
        for i, f in enumerate(pat):
            add_stereo(L, R, marimba(f, 0.5, 0.66), cur + i * 0.42, -0.7 + (i / 5) * 1.4)
        fp = s2_flute[bar % 4]
        fc = cur + 0.1
        p0 = float(np.sin(bar * 0.8) * 0.75)
        for f, d in fp:
            add_stereo(L, R, sunny_flute(f, d, 0.72), fc, p0, -p0 * 0.6)
            fc += d
        cur += 3.1

    # ---- SECTION 3 (1:30 - 2:15): Afternoon Stroll in D major (upbeat piano + shaker) ----
    s3_chords = [
        (146.83, [293.66, 369.99, 440.00, 587.33]),  # D
        (110.00, [220.00, 277.18, 329.63, 440.00]),  # A
        (123.47, [246.94, 293.66, 369.99, 493.88]),  # Bm
        (98.00,  [196.00, 246.94, 293.66, 392.00]),  # G
    ]
    cur = 90.0
    for bar in range(16):
        b, ch = s3_chords[bar % 4]
        add_stereo(L, R, bright_piano(b, 2.2, 0.72), cur, -0.25)
        for beat in range(4):
            bt = cur + beat * 0.65
            add_stereo(L, R, shaker, bt, -0.65 if beat % 2 == 0 else 0.65)
            add_stereo(L, R, shaker, bt + 0.32, 0.65 if beat % 2 == 0 else -0.65)
            if beat in (0, 2):
                for j, f in enumerate(ch):
                    add_stereo(L, R, bright_piano(f, 0.9, 0.56), bt + j * 0.02, -0.5 + j * 0.33)
        add_stereo(L, R, sunny_flute(ch[-1] * (1.25 if bar % 2 == 0 else 1.0), 1.4, 0.62), cur + 0.65, float(np.cos(bar * 0.6) * 0.75))
        cur += 2.6

    # ---- SECTION 4 (2:15 - 3:00): Golden Sunset in G major ----
    s4_chords = [
        [196.00, 246.94, 293.66, 493.88],
        [130.81, 196.00, 261.63, 392.00],
        [146.83, 220.00, 293.66, 440.00],
        [196.00, 246.94, 392.00, 587.33],
    ]
    cur = 135.0
    for bar in range(10):
        ch = s4_chords[bar % 4]
        for i, f in enumerate(ch):
            pan = -0.65 + (i / 3) * 1.3
            add_stereo(L, R, bright_piano(f, 4.5, 0.58), cur + i * 0.25, pan)
            add_stereo(L, R, acoustic_pluck(f * 2.0, 2.5, 0.35), cur + 1.2 + i * 0.35, -pan * 0.8)
        cur += 4.2

    # Bright, clean, non-muddy stereo reverb
    taps_l = [(0.067, 0.22), (0.129, 0.16), (0.217, 0.10)]
    taps_r = [(0.083, 0.21), (0.147, 0.15), (0.241, 0.10)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.72 + R[:-d] * 0.28) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.72 + L[:-d] * 0.28) * g
    lp = signal.butter(2, 4200.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.94 + signal.sosfilt(lp, rl).astype(np.float32) * 0.26
    R = R * 0.94 + signal.sosfilt(lp, rr).astype(np.float32) * 0.26

    # Clean fade in (1.5s) / fade out (4s) + soft limiter + normalize
    fi, fo = int(1.5 * SR), int(4.0 * SR)
    L[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    L, R = np.tanh(L * 1.2), np.tanh(R * 1.2)
    gain = 0.891 / max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    pcm = np.empty(TOTAL * 2, dtype=np.int16)
    pcm[0::2] = np.clip(L * gain * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(R * gain * 32767.0, -32767, 32767).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    with open(out_path, "wb") as f:
        f.write(enc.encode(pcm.tobytes()) + enc.flush())

    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({DURATION/60:.1f} min, {mb:.2f} MB, 192 kbps MP3)")


if __name__ == "__main__":
    main()
