#!/usr/bin/env python3
"""
Generate a 5-minute spatialized Deep Focus Study soundtrack encoded directly
to 192 kbps MP3 in downloads/06_deep_focus_study.mp3 (no raw WAV written).
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 300.0  # 5 minutes (~6.87 MB at 192 kbps MP3)
TOTAL = int(SR * DURATION)
RNG = np.random.default_rng(777)

N = {
    "C2": 65.41, "G2": 98.00, "A2": 110.00, "F2": 87.31,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "G5": 783.99,
}

# Calm, repetitive, non-distracting focus chords (Cmaj9 -> Am9 -> Fmaj9 -> G6)
CHORDS = [
    ("C2", ["C3", "G3", "B3", "D4", "E4"]),
    ("A2", ["A3", "E4", "G4", "B3", "C4"]),
    ("F2", ["F3", "C4", "E4", "G4", "A3"]),
    ("G2", ["G3", "D4", "E4", "A3", "B3"]),
]


def felt_piano_note(freq: float, dur: float, vel: float = 0.65) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = 1.0 - np.exp(-t * 60.0)  # extra soft felt attack for study
    decay = 0.62 + (freq / 800.0) * 0.9
    env = att * np.exp(-t * decay)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.24 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.9)
        + 0.08 * np.sin(2 * np.pi * freq * 3.002 * t) * np.exp(-t * 3.2)
    )
    fade = min(int(SR * 0.12), n // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return (sig * env * vel * 0.22).astype(np.float32)


def add_stereo(L: np.ndarray, R: np.ndarray, mono: np.ndarray, start_s: float, p0: float, p1: float) -> None:
    idx = int(start_s * SR)
    if idx >= TOTAL:
        return
    end = min(TOTAL, idx + len(mono))
    seg = mono[: end - idx]
    p = np.linspace(np.clip(p0, -1.0, 1.0), np.clip(p1, -1.0, 1.0), len(seg), dtype=np.float32)
    ang = (p + 1.0) * (np.pi / 4.0)
    L[idx:end] += seg * np.cos(ang)
    R[idx:end] += seg * np.sin(ang)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "06_deep_focus_study.mp3")

    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    t_full = np.arange(TOTAL, dtype=np.float32) / SR

    # 1. Soft stereo warm air / study room ambience (masks distractions)
    sos = signal.butter(2, [180.0 / (SR / 2), 1800.0 / (SR / 2)], btype="bandpass", output="sos")
    L += signal.sosfilt(sos, RNG.normal(0.0, 1.0, TOTAL).astype(np.float32)) * 0.018
    R += signal.sosfilt(sos, RNG.normal(0.0, 1.0, TOTAL).astype(np.float32)) * 0.018

    # 2. Gentle alpha-wave-style warm pad (140 Hz L / 150 Hz R soft subtle beat)
    swell = 0.028 * (0.65 + 0.35 * np.sin(2 * np.pi * 0.04 * t_full))
    L += np.sin(2 * np.pi * 130.81 * t_full) * swell
    R += np.sin(2 * np.pi * 130.81 * t_full) * swell
    L += np.sin(2 * np.pi * 196.00 * t_full) * swell * 0.45
    R += np.sin(2 * np.pi * 206.00 * t_full) * swell * 0.45  # subtle 10 Hz gentle shimmer

    # 3. Slow, hypnotic felt piano chords drifting gently side to side
    cursor = 0.8
    bar = 0
    while cursor < DURATION - 6.0:
        bass, notes = CHORDS[bar % len(CHORDS)]
        drift = float(np.sin(bar * 0.45) * 0.72)
        add_stereo(L, R, felt_piano_note(N[bass], 8.0, 0.58), cursor, -drift * 0.4, drift * 0.4)
        for i, note in enumerate(notes):
            p0 = float(np.clip(-0.6 + i * 0.3 + drift * 0.25, -0.88, 0.88))
            p1 = float(np.clip(p0 + (-0.28 if bar % 2 else 0.28), -0.88, 0.88))
            add_stereo(L, R, felt_piano_note(N[note], 6.8, 0.52 + (i % 2) * 0.08), cursor + 0.55 + i * 0.72, p0, p1)
        cursor += 6.4
        bar += 1

    # 4. Warm stereo reverb
    taps_l = [(0.089, 0.28), (0.163, 0.21), (0.277, 0.15), (0.431, 0.10)]
    taps_r = [(0.103, 0.27), (0.181, 0.20), (0.293, 0.14), (0.467, 0.10)]
    rl = np.zeros_like(L)
    rr = np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.68 + R[:-d] * 0.32) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.68 + L[:-d] * 0.32) * g
    lp = signal.butter(2, 2600.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.9 + signal.sosfilt(lp, rl).astype(np.float32) * 0.38
    R = R * 0.9 + signal.sosfilt(lp, rr).astype(np.float32) * 0.38

    # 5. Smooth fade in (4s) / fade out (6s) + soft limiter + normalize
    fi, fo = int(4.0 * SR), int(6.0 * SR)
    L[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    L = np.tanh(L * 1.2)
    R = np.tanh(R * 1.2)
    peak = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    gain = 0.85 / peak
    L *= gain
    R *= gain

    pcm = np.empty(TOTAL * 2, dtype=np.int16)
    pcm[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    data = enc.encode(pcm.tobytes()) + enc.flush()
    with open(out_path, "wb") as f:
        f.write(data)

    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({DURATION/60:.1f} min, {mb:.2f} MB, 192 kbps MP3)")


if __name__ == "__main__":
    main()
