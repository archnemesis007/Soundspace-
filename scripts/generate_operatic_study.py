#!/usr/bin/env python3
"""
Generate a 6-minute through-composed, operatic-style relaxing study soundtrack:
  downloads/10_operatic_horizon_study.mp3 (192 kbps MP3, ~8.24 MB < 20 MB)

Unlike loop-based tracks, every minute moves through a new musical act, key,
and instrument pairing like an opera overture:
  Act 1 (0:00-1:00) Overture          - F major  | Solo warm cello + harp ripples
  Act 2 (1:00-2:00) Whispering Choir  - D minor  | Formant choir swell + deep bass
  Act 3 (2:00-3:10) Chamber Dialogue  - Bb major | Woodwind & string call-and-response
  Act 4 (3:10-4:20) Rising Aria       - G minor -> C major | Sweeping string ensemble
  Act 5 (4:20-5:15) Glass Interlude   - A minor  | Delicate celesta + stereo harp
  Act 6 (5:15-6:00) Serene Finale     - F major  | Warm strings + choir home cadence
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 360.0  # 6 minutes => ~8.24 MB at 192 kbps MP3
TOTAL = int(SR * DURATION)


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


def bowed_string(freq: float, dur: float, vel: float = 0.65, vib_rate: float = 4.8) -> np.ndarray:
    """Warm cello / violin ensemble voice with smooth bow attack and gentle vibrato."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = min(int(SR * 0.65), n // 3)
    rel = min(int(SR * 0.90), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))

    vib = 1.0 + 0.0055 * np.clip((t - 0.3) / 0.8, 0.0, 1.0) * np.sin(2 * np.pi * vib_rate * t)
    ph1 = 2 * np.pi * np.cumsum(freq * vib) / SR
    ph2 = 2 * np.pi * np.cumsum(freq * 1.003 * vib) / SR  # gentle ensemble chorus
    raw = (
        0.55 * np.sin(ph1) + 0.35 * np.sin(ph2)
        + 0.28 * np.sin(2 * ph1) + 0.14 * np.sin(3 * ph1)
    )
    cutoff = min(SR / 2 - 200.0, max(900.0, freq * 3.8))
    sos = signal.butter(2, cutoff / (SR / 2), btype="lowpass", output="sos")
    warm = signal.sosfilt(sos, raw).astype(np.float32)
    return (warm * env * vel * 0.20).astype(np.float32)


def choir_vowel(freq: float, dur: float, vel: float = 0.55) -> np.ndarray:
    """Ethereal soft operatic choir pad using gentle bandpass formant shaping."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = min(int(SR * 1.1), n // 3)
    rel = min(int(SR * 1.4), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))

    vib = 1.0 + 0.004 * np.sin(2 * np.pi * 4.4 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    # Soft saw-like harmonic blend shaped like an "oo/ah" vowel
    src = 0.6 * np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph) + 0.1 * np.sin(4 * ph)
    sos = signal.butter(2, [340.0 / (SR / 2), 1150.0 / (SR / 2)], btype="bandpass", output="sos")
    vox = signal.sosfilt(sos, src).astype(np.float32)
    return (vox * env * vel * 0.28).astype(np.float32)


def celesta_harp(freq: float, dur: float, vel: float = 0.55) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 150.0)) * np.exp(-t * (1.5 + freq / 700.0))
    s = 0.92 * np.sin(2 * np.pi * freq * t) + 0.32 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3.0)
    return (s * env * vel * 0.16).astype(np.float32)


def woodwind(freq: float, dur: float, vel: float = 0.6) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.22), n // 3), min(int(SR * 0.35), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.005 * np.clip((t - 0.2) / 0.5, 0.0, 1.0) * np.sin(2 * np.pi * 5.0 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    s = 0.85 * np.sin(ph) + 0.15 * np.sin(2 * ph) + 0.22 * np.sin(3 * ph)
    return (s * env * vel * 0.16).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "10_operatic_horizon_study.mp3")
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)

    # ---- ACT 1 (0:00 - 1:00): Overture in F major (Solo Cello + Harp) ----
    act1_mel = [
        (174.61, 8.0), (220.00, 6.0), (261.63, 7.0), (233.08, 5.0),
        (220.00, 6.0), (196.00, 6.0), (174.61, 8.0), (261.63, 7.0), (293.66, 7.0),
    ]
    cur = 0.8
    for i, (f, d) in enumerate(act1_mel):
        add_stereo(L, R, bowed_string(f, d + 1.5, 0.62, 4.4), cur, -0.35 + i * 0.08, 0.2 - i * 0.05)
        for k, hf in enumerate([f * 2, f * 2.5, f * 3]):
            add_stereo(L, R, celesta_harp(hf, 4.0, 0.38), cur + 1.2 + k * 1.4, -0.75 + k * 0.75)
        cur += d

    # ---- ACT 2 (1:00 - 2:00): Whispering Choir in D minor ----
    act2_chords = [
        (146.83, [293.66, 349.23, 440.00], 12.0),
        (116.54, [233.08, 293.66, 349.23], 12.0),
        (130.81, [261.63, 329.63, 392.00], 12.0),
        (110.00, [220.00, 261.63, 329.63], 12.0),
        (146.83, [293.66, 349.23, 523.25], 12.0),
    ]
    cur = 58.0
    for idx, (b, ch, d) in enumerate(act2_chords):
        add_stereo(L, R, bowed_string(b, d + 2.0, 0.55), cur, -0.25, 0.25)
        for j, vf in enumerate(ch):
            p0 = -0.8 + j * 0.8
            add_stereo(L, R, choir_vowel(vf, d + 1.5, 0.65), cur + 0.5, p0, -p0)
        cur += d

    # ---- ACT 3 (2:00 - 3:10): Chamber Dialogue in Bb major ----
    act3_pairs = [
        (233.08, 466.16, 523.25, 587.33),
        (196.00, 392.00, 466.16, 523.25),
        (155.56, 311.13, 392.00, 466.16),
        (174.61, 349.23, 440.00, 523.25),
        (233.08, 466.16, 587.33, 698.46),
        (174.61, 440.00, 392.00, 349.23),
    ]
    cur = 118.0
    for i, (b, w1, w2, s1) in enumerate(act3_pairs):
        add_stereo(L, R, bowed_string(b, 10.5, 0.58), cur, -0.4, 0.4)
        add_stereo(L, R, woodwind(w1, 4.2, 0.62), cur + 0.5, -0.78, -0.25)
        add_stereo(L, R, woodwind(w2, 4.4, 0.58), cur + 4.8, -0.25, 0.55)
        add_stereo(L, R, bowed_string(s1, 6.2, 0.55, 5.1), cur + 5.8, 0.78, -0.2)
        cur += 11.5

    # ---- ACT 4 (3:10 - 4:20): Rising Aria (G minor -> C major) ----
    act4_arc = [
        (196.00, [293.66, 392.00, 466.16], 11.0, 0.62),
        (155.56, [311.13, 392.00, 523.25], 11.0, 0.68),
        (130.81, [261.63, 329.63, 523.25], 11.0, 0.74),
        (146.83, [293.66, 392.00, 587.33], 12.0, 0.80),
        (130.81, [329.63, 392.00, 659.25], 13.0, 0.84),
        (196.00, [293.66, 392.00, 587.33], 12.0, 0.66),
    ]
    cur = 188.0
    for i, (b, ch, d, vel) in enumerate(act4_arc):
        add_stereo(L, R, bowed_string(b, d + 2.0, vel * 0.9), cur, 0.0)
        for j, f in enumerate(ch):
            pan = -0.82 + j * 0.82
            add_stereo(L, R, bowed_string(f, d + 1.5, vel * 0.82, 5.0), cur + 0.3, pan, -pan * 0.5)
            add_stereo(L, R, choir_vowel(f, d + 1.8, vel * 0.62), cur + 0.8, -pan, pan * 0.6)
        cur += d

    # ---- ACT 5 (4:20 - 5:15): Glass Interlude in A minor ----
    act5_notes = [440.00, 523.25, 659.25, 587.33, 493.88, 392.00, 440.00, 659.25, 783.99, 659.25, 523.25, 440.00]
    cur = 258.0
    for i, f in enumerate(act5_notes):
        p = float(np.sin(i * 0.85) * 0.88)
        add_stereo(L, R, celesta_harp(f, 5.5, 0.62), cur, p, -p * 0.3)
        if i % 3 == 0:
            add_stereo(L, R, bowed_string(f / 4.0, 11.0, 0.48), cur, -p * 0.5, p * 0.5)
        cur += 4.5

    # ---- ACT 6 (5:15 - 6:00): Serene Finale in F major ----
    finale = [
        (174.61, [261.63, 349.23, 440.00], 14.0),
        (130.81, [261.63, 329.63, 392.00], 14.0),
        (174.61, [220.00, 261.63, 349.23, 523.25], 17.0),
    ]
    cur = 313.0
    for b, ch, d in finale:
        add_stereo(L, R, bowed_string(b, d + 2.0, 0.60), cur, 0.0)
        for j, f in enumerate(ch):
            pan = -0.75 + (j / max(1, len(ch) - 1)) * 1.5
            add_stereo(L, R, choir_vowel(f, d + 1.5, 0.58), cur + 0.4, pan, -pan * 0.3)
            add_stereo(L, R, bowed_string(f, d + 1.0, 0.45), cur + 0.2, -pan * 0.5)
        cur += d

    # Wide opera-hall stereo reverb
    taps_l = [(0.089, 0.30), (0.163, 0.23), (0.277, 0.17), (0.431, 0.12), (0.619, 0.08)]
    taps_r = [(0.107, 0.29), (0.181, 0.22), (0.293, 0.16), (0.467, 0.11), (0.653, 0.08)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.66 + R[:-d] * 0.34) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.66 + L[:-d] * 0.34) * g
    lp = signal.butter(2, 3100.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.88 + signal.sosfilt(lp, rl).astype(np.float32) * 0.42
    R = R * 0.88 + signal.sosfilt(lp, rr).astype(np.float32) * 0.42

    # Fade in (4s) / fade out (9s) + soft limiter + normalize
    fi, fo = int(4.0 * SR), int(9.0 * SR)
    L[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    L, R = np.tanh(L * 1.25), np.tanh(R * 1.25)
    gain = 0.87 / max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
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
