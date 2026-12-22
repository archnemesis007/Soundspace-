#!/usr/bin/env python3
"""
Generate a 100% original, energetic NCS-style melodic EDM / future-house anthem
with wide Dolby Atmos-inspired spatial sweeps, punchy drums, euphoric build-up,
and soaring supersaw drop:
  downloads/12_ncs_style_spatial_anthem.mp3 (2:30, 192 kbps MP3, ~3.43 MB)
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 150.0  # 2:30
TOTAL = int(SR * DURATION)
BPM = 128.0
BEAT = 60.0 / BPM
BAR = BEAT * 4.0
RNG = np.random.default_rng(1280)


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


def edm_kick() -> np.ndarray:
    n = int(SR * 0.28)
    t = np.arange(n, dtype=np.float32) / SR
    f = 48.0 + 110.0 * np.exp(-t * 36.0)
    click = np.sin(2 * np.pi * 2200.0 * t) * np.exp(-t * 250.0) * 0.18
    return ((np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11.5) + click) * 0.42).astype(np.float32)


def edm_clap() -> np.ndarray:
    n = int(SR * 0.18)
    t = np.arange(n, dtype=np.float32) / SR
    sos = signal.butter(2, [900.0 / (SR / 2), 4800.0 / (SR / 2)], btype="bandpass", output="sos")
    noise = signal.sosfilt(sos, RNG.normal(0, 1, n).astype(np.float32)).astype(np.float32)
    env = np.exp(-t * 24.0) + 0.45 * np.exp(-np.maximum(0, t - 0.014) * 35.0)
    return (noise * env * 0.24).astype(np.float32)


def hihat(open_hat: bool = False) -> np.ndarray:
    n = int(SR * (0.14 if open_hat else 0.05))
    t = np.arange(n, dtype=np.float32) / SR
    sos = signal.butter(2, 6500.0 / (SR / 2), btype="highpass", output="sos")
    noise = signal.sosfilt(sos, RNG.normal(0, 1, n).astype(np.float32)).astype(np.float32)
    env = np.exp(-t * (18.0 if open_hat else 70.0))
    return (noise * env * 0.10).astype(np.float32)


def supersaw(freq: float, dur: float, vel: float = 0.65) -> np.ndarray:
    """Lush detuned 5-voice saw lead/chord synth."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    detunes = [-0.012, -0.005, 0.0, 0.005, 0.012]
    sig = np.zeros(n, dtype=np.float32)
    for d in detunes:
        f = freq * (1.0 + d)
        sig += (
            0.55 * np.sin(2 * np.pi * f * t)
            + 0.28 * np.sin(2 * np.pi * 2 * f * t)
            + 0.15 * np.sin(2 * np.pi * 3 * f * t)
            + 0.08 * np.sin(2 * np.pi * 4 * f * t)
        )
    sig /= len(detunes)
    att = min(int(SR * 0.025), n // 3)
    rel = min(int(SR * 0.10), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = np.linspace(0, 1, att, dtype=np.float32)
    env[-rel:] = np.linspace(1, 0, rel, dtype=np.float32)
    return (sig * env * vel * 0.24).astype(np.float32)


def sub_bass(freq: float, dur: float, vel: float = 0.65) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * 2.2)
    # Slight 2nd harmonic so phone speakers can hear the bass punch!
    s = 0.78 * np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * 2 * freq * t)
    return (s * env * vel * 0.24).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "12_ncs_style_spatial_anthem.mp3")
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)

    kick = edm_kick()
    clap = edm_clap()
    hat_c = hihat(False)
    hat_o = hihat(True)

    # Classic uplifting EDM progression: Am -> F -> C -> G
    chords = [
        (110.00, [220.00, 261.63, 329.63, 440.00], [(659.25, 0.0, 0.75), (659.25, 0.75, 0.75), (587.33, 1.5, 0.5), (523.25, 2.0, 1.0), (587.33, 3.0, 1.0)]),
        (87.31,  [174.61, 220.00, 261.63, 349.23], [(523.25, 0.0, 0.75), (659.25, 0.75, 0.75), (523.25, 1.5, 0.5), (440.00, 2.0, 1.0), (523.25, 3.0, 1.0)]),
        (130.81, [261.63, 329.63, 392.00, 523.25], [(659.25, 0.0, 0.75), (783.99, 0.75, 0.75), (659.25, 1.5, 0.5), (587.33, 2.0, 1.0), (523.25, 3.0, 1.0)]),
        (98.00,  [196.00, 246.94, 293.66, 392.00], [(587.33, 0.0, 0.75), (659.25, 0.75, 0.75), (587.33, 1.5, 0.5), (493.88, 2.0, 1.0), (440.00, 3.0, 1.0)]),
    ]

    n_bars = int((DURATION - 2.0) / BAR)
    for bar in range(n_bars):
        t0 = 0.2 + bar * BAR
        prog = bar / max(1, n_bars)
        # Structure:
        # 0.00-0.12 Intro (spatial pluck + hats)
        # 0.12-0.24 Build (snare/clap roll rising)
        # 0.24-0.56 Drop 1 (full NCS energy + orbiting supersaw)
        # 0.56-0.70 Breakdown + Build 2
        # 0.70-0.94 Drop 2 (max energy + wider stereo sweeps)
        # 0.94-1.00 Clean Outro
        in_drop = (0.24 <= prog < 0.56) or (0.70 <= prog < 0.94)
        in_build = (0.12 <= prog < 0.24) or (0.56 <= prog < 0.70)
        bass_f, ch, mel = chords[bar % 4]

        sway = float(np.sin(bar * 0.78) * 0.90)

        if in_drop:
            # 4-on-the-floor punchy kick + crisp clap on 2 & 4 + stereo offbeat hats
            for b in range(4):
                add_stereo(L, R, kick, t0 + b * BEAT, 0.0)
                if b in (1, 3):
                    add_stereo(L, R, clap, t0 + b * BEAT, -0.15 if b == 1 else 0.15)
                add_stereo(L, R, hat_o, t0 + (b + 0.5) * BEAT, -0.72 if b % 2 == 0 else 0.72)
                # Sidechain-like pumping bass offbeat
                add_stereo(L, R, sub_bass(bass_f, BEAT * 0.6, 0.75), t0 + (b + 0.5) * BEAT, 0.0)

            # Wide euphoric supersaw chord stabs
            for j, cf in enumerate(ch):
                p = -0.82 + (j / max(1, len(ch) - 1)) * 1.64
                add_stereo(L, R, supersaw(cf, BEAT * 0.95, 0.56), t0 + 0.0 * BEAT, p)
                add_stereo(L, R, supersaw(cf, BEAT * 0.95, 0.52), t0 + 1.5 * BEAT, -p)
                add_stereo(L, R, supersaw(cf, BEAT * 0.95, 0.56), t0 + 3.0 * BEAT, p)

            # Soaring orbiting lead melody (Dolby Atmos-style sweep L <-> R)
            for mf, off, db in mel:
                add_stereo(L, R, supersaw(mf, db * BEAT * 0.92, 0.85), t0 + off * BEAT, sway, -sway * 0.8)

        elif in_build:
            # Rising clap/hat build-up
            subdiv = 4 if (prog > 0.20 or prog > 0.66) else 2
            for s in range(subdiv * 4):
                st = t0 + s * (BEAT / subdiv)
                add_stereo(L, R, clap if s % 2 == 0 else hat_c, st, float(np.sin(s * 0.9) * 0.7))
            for j, cf in enumerate(ch):
                add_stereo(L, R, supersaw(cf, BAR * 0.95, 0.36), t0, -0.7 + j * 0.46, 0.7 - j * 0.46)

        else:
            # Clean intro / outro airy arpeggio
            for i, cf in enumerate(ch):
                add_stereo(L, R, supersaw(cf * 2.0, BEAT * 0.85, 0.36), t0 + i * BEAT, -0.75 + i * 0.5)
                add_stereo(L, R, hat_c, t0 + (i + 0.5) * BEAT, 0.6 if i % 2 else -0.6)

    # Wide crisp stereo reverb
    taps_l = [(0.061, 0.22), (0.123, 0.16), (0.211, 0.10)]
    taps_r = [(0.077, 0.21), (0.139, 0.15), (0.233, 0.10)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.72 + R[:-d] * 0.28) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.72 + L[:-d] * 0.28) * g
    lp = signal.butter(2, 4800.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.94 + signal.sosfilt(lp, rl).astype(np.float32) * 0.24
    R = R * 0.94 + signal.sosfilt(lp, rr).astype(np.float32) * 0.24

    # Fade in (1s) / out (3s) + punchy soft limiter + normalize
    fi, fo = int(1.0 * SR), int(3.0 * SR)
    L[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    L, R = np.tanh(L * 1.35), np.tanh(R * 1.35)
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
    print(f"Done! Saved {out_path} ({DURATION/60:.2f} min, {mb:.2f} MB, 192 kbps MP3)")


if __name__ == "__main__":
    main()
