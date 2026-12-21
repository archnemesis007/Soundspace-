#!/usr/bin/env python3
"""
Generate a distinct 10-minute spatialized Deep Study soundtrack:
  downloads/09_celestial_study_10min.mp3 (192 kbps MP3, ~13.73 MB < 20 MB)

Instruments (different from 06_deep_focus_study.mp3):
  - Warm Rhodes-style electric piano with subtle stereo tremolo
  - Plucked acoustic harp / kalimba notes drifting L <-> R
  - Low warm bowed cello-like drone pad
  - Soft Tibetan singing bowl chimes marking transitions
  - Gentle stereo night wind / soft rain bed
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 600.0  # 10 minutes
TOTAL = int(SR * DURATION)
RNG = np.random.default_rng(1080)

# D Lydian / Warm Study movements
MOVEMENTS = [
    [(146.83, [293.66, 369.99, 440.00, 554.37, 659.25]), (123.47, [246.94, 329.63, 369.99, 440.00, 587.33])],
    [(98.00,  [246.94, 293.66, 369.99, 440.00, 493.88]), (110.00, [220.00, 293.66, 329.63, 369.99, 554.37])],
    [(92.50,  [220.00, 277.18, 329.63, 440.00, 493.88]), (82.41,  [246.94, 293.66, 369.99, 440.00, 587.33])],
]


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


def rhodes_note(freq: float, dur: float, vel: float = 0.65) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 75.0)) * np.exp(-t * (0.55 + freq / 1100.0))
    trem = 0.88 + 0.12 * np.sin(2 * np.pi * 3.2 * t)
    s = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.22 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 2.2)
        + 0.08 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t * 6.5)
    )
    return (s * env * trem * vel * 0.18).astype(np.float32)


def harp_pluck(freq: float, dur: float, vel: float = 0.55) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 180.0)) * np.exp(-t * (1.8 + freq / 600.0))
    s = (
        0.95 * np.sin(2 * np.pi * freq * t)
        + 0.42 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3.8)
        + 0.18 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 6.5)
    )
    return (s * env * vel * 0.16).astype(np.float32)


def singing_bowl(freq: float, dur: float = 12.0) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 14.0)) * np.exp(-t * 0.34)
    s = (
        0.65 * np.sin(2 * np.pi * freq * t)
        + 0.25 * np.sin(2 * np.pi * freq * 2.71 * t) * np.exp(-t * 0.8)
        + 0.12 * np.sin(2 * np.pi * freq * 5.04 * t) * np.exp(-t * 1.4)
    )
    return (s * env * 0.09).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "09_celestial_study_10min.mp3")

    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    t_full = np.arange(TOTAL, dtype=np.float32) / SR

    # 1. Soft stereo night wind / light rain bed
    sos = signal.butter(2, [280.0 / (SR / 2), 2400.0 / (SR / 2)], btype="bandpass", output="sos")
    L += signal.sosfilt(sos, RNG.normal(0, 1, TOTAL).astype(np.float32)) * 0.015
    R += signal.sosfilt(sos, RNG.normal(0, 1, TOTAL).astype(np.float32)) * 0.015

    # 2. Low warm bowed cello-like drone (D2 + A2) slowly breathing
    breath = 0.036 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.028 * t_full))
    L += (0.65 * np.sin(2 * np.pi * 73.42 * t_full) + 0.35 * np.sin(2 * np.pi * 110.00 * t_full)) * breath
    R += (0.65 * np.sin(2 * np.pi * 73.42 * t_full * 1.0006) + 0.35 * np.sin(2 * np.pi * 110.00 * t_full * 0.9994)) * breath

    # 3. Evolving Rhodes chords + acoustic harp/kalimba plucks across 3 movements
    cursor = 1.0
    step = 0
    while cursor < DURATION - 8.0:
        mov_idx = int((cursor / DURATION) * len(MOVEMENTS)) % len(MOVEMENTS)
        bass, notes = MOVEMENTS[mov_idx][step % 2]
        drift = float(np.sin(step * 0.48) * 0.78)

        # Warm Rhodes pad chord
        add_stereo(L, R, rhodes_note(bass, 8.5, 0.62), cursor, -drift * 0.4, drift * 0.4)
        for i, f in enumerate(notes[:4]):
            p = float(np.clip(-0.55 + i * 0.36 + drift * 0.22, -0.9, 0.9))
            add_stereo(L, R, rhodes_note(f, 7.2, 0.50), cursor + 0.15 + i * 0.12, p)

        # Delicate harp/kalimba plucks wandering side to side
        n_plucks = 5 + (step % 3)
        for k in range(n_plucks):
            f = notes[(k + step) % len(notes)] * (2.0 if k % 3 == 0 else 1.0)
            pt = cursor + 0.6 + k * RNG.uniform(0.75, 1.15)
            p0 = float(np.sin((step * 5 + k) * 0.62) * 0.88)
            add_stereo(L, R, harp_pluck(f, 3.6, RNG.uniform(0.45, 0.68)), pt, p0, -p0 * 0.35)

        # Soft Tibetan singing bowl every ~45 seconds (every 6th bar)
        if step % 6 == 0:
            bowl_f = [293.66, 369.99, 440.00][(step // 6) % 3]
            bp = float(np.sin(step * 0.3) * 0.7)
            add_stereo(L, R, singing_bowl(bowl_f, 12.0), cursor, bp, -bp * 0.6)

        cursor += 7.2
        step += 1

    # 4. Warm spacious stereo reverb
    taps_l = [(0.093, 0.28), (0.169, 0.21), (0.283, 0.15), (0.439, 0.10)]
    taps_r = [(0.109, 0.27), (0.187, 0.20), (0.301, 0.14), (0.471, 0.10)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.68 + R[:-d] * 0.32) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.68 + L[:-d] * 0.32) * g
    lp = signal.butter(2, 2800.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.90 + signal.sosfilt(lp, rl).astype(np.float32) * 0.38
    R = R * 0.90 + signal.sosfilt(lp, rr).astype(np.float32) * 0.38

    # 5. Smooth fade-in (5s) / fade-out (8s) + soft limiter + normalize
    fi, fo = int(5.0 * SR), int(8.0 * SR)
    L[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    L, R = np.tanh(L * 1.2), np.tanh(R * 1.2)
    gain = 0.86 / max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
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
