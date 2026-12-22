#!/usr/bin/env python3
"""
Generate a 100% original 2:10 romantic slow-dance soundtrack inspired by the
sweet Parisian slow-dance mood (tender 3/4 waltz, warm piano, sparkling
music box / celesta, and soft silky strings):
  downloads/11_paris_slow_dance.mp3 (192 kbps MP3, ~2.98 MB)
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 130.0  # 2:10
TOTAL = int(SR * DURATION)
BPM = 84.0
BEAT = 60.0 / BPM
BAR = BEAT * 3.0  # Tender 3/4 slow waltz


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


def warm_piano(freq: float, dur: float, vel: float = 0.7) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 110.0)) * np.exp(-t * (0.95 + freq / 720.0))
    s = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.36 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.8)
        + 0.14 * np.sin(2 * np.pi * freq * 3.002 * t) * np.exp(-t * 3.0)
    )
    fade = min(int(SR * 0.08), n // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return (s * env * vel * 0.22).astype(np.float32)


def music_box(freq: float, dur: float = 2.4, vel: float = 0.52) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 280.0)) * np.exp(-t * 2.2)
    s = (
        0.85 * np.sin(2 * np.pi * freq * t)
        + 0.35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3.6)
        + 0.15 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 6.0)
    )
    return (s * env * vel * 0.14).astype(np.float32)


def silky_string(freq: float, dur: float, vel: float = 0.5) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.55), n // 3), min(int(SR * 0.75), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.0045 * np.clip((t - 0.25) / 0.6, 0, 1) * np.sin(2 * np.pi * 4.8 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    raw = 0.75 * np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)
    sos = signal.butter(2, min(SR / 2 - 200.0, max(1200.0, freq * 3.6)) / (SR / 2), btype="lowpass", output="sos")
    return (signal.sosfilt(sos, raw).astype(np.float32) * env * vel * 0.14).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "11_paris_slow_dance.mp3")
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)

    # F major romantic waltz progression
    # (bass, [chord], [(mel_freq, beat_offset, dur_beats)])
    verse = [
        (174.61, [261.63, 349.23, 440.00], [(523.25, 0.0, 1.5), (587.33, 1.5, 1.5)]),  # Fmaj
        (146.83, [220.00, 293.66, 349.23], [(659.25, 0.0, 2.0), (587.33, 2.0, 1.0)]),  # Dm
        (116.54, [233.08, 293.66, 349.23], [(523.25, 0.0, 1.5), (440.00, 1.5, 1.5)]),  # Bbmaj
        (130.81, [261.63, 329.63, 392.00], [(466.16, 0.0, 2.0), (440.00, 2.0, 1.0)]),  # C7-ish
    ]
    bridge = [
        (196.00, [293.66, 349.23, 466.16], [(587.33, 0.0, 1.5), (659.25, 1.5, 1.5)]),  # Gm7
        (130.81, [261.63, 329.63, 466.16], [(698.46, 0.0, 2.0), (659.25, 2.0, 1.0)]),  # C9
        (174.61, [261.63, 349.23, 440.00], [(587.33, 0.0, 1.5), (523.25, 1.5, 1.5)]),  # Fmaj7
        (146.83, [220.00, 293.66, 440.00], [(440.00, 0.0, 3.0)]),                      # Dm
    ]

    # Build ~58 bars of tender 3/4 slow dance
    total_bars = int((DURATION - 4.0) / BAR)
    for bar in range(total_bars):
        t0 = 0.6 + bar * BAR
        prog = bar / max(1, total_bars)
        section = verse if not (0.42 <= prog < 0.68) else bridge
        bass, ch, mel = section[bar % len(section)]

        # Gentle swaying pan like slow dancing L <-> R
        sway = float(np.sin(bar * 0.55) * 0.68)

        # Classic 3/4 waltz left-hand: Bass on 1, warm chord on 2 & 3
        add_stereo(L, R, warm_piano(bass, BAR * 0.95, 0.66), t0, -0.25)
        for k in (1, 2):
            for j, f in enumerate(ch):
                add_stereo(L, R, warm_piano(f, BEAT * 1.15, 0.42), t0 + k * BEAT + j * 0.015, sway * 0.5)

        # Melody (piano + sparkling music box echo from bar 4 onward)
        if bar >= 2:
            for mf, off, db in mel:
                mt = t0 + off * BEAT
                add_stereo(L, R, warm_piano(mf, db * BEAT * 1.25, 0.72), mt, sway * 0.65, -sway * 0.35)
                if bar >= 6 and prog < 0.90:
                    add_stereo(L, R, music_box(mf * 2.0, 2.2, 0.48), mt + 0.08, -sway * 0.75, sway * 0.55)

        # Soft silky strings enter during chorus/bridge & warm ending
        if 0.28 <= prog < 0.92:
            s_vel = 0.60 if 0.42 <= prog < 0.72 else 0.42
            add_stereo(L, R, silky_string(ch[0], BAR * 1.08, s_vel * 0.75), t0, -0.7, 0.2)
            add_stereo(L, R, silky_string(ch[-1], BAR * 1.08, s_vel), t0, 0.7, -0.2)

    # Final resolving F major chord with soft sparkle
    tf = 0.6 + total_bars * BAR - 1.2
    for i, f in enumerate([174.61, 261.63, 349.23, 440.00, 523.25]):
        add_stereo(L, R, warm_piano(f, 5.5, 0.62), tf + i * 0.14, -0.6 + i * 0.3)
        if i >= 2:
            add_stereo(L, R, music_box(f * 2.0, 3.8, 0.45), tf + 0.4 + i * 0.22, 0.6 - i * 0.25)

    # Warm romantic hall stereo reverb
    taps_l = [(0.079, 0.28), (0.149, 0.21), (0.257, 0.15), (0.397, 0.10)]
    taps_r = [(0.097, 0.27), (0.167, 0.20), (0.277, 0.14), (0.421, 0.10)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.70 + R[:-d] * 0.30) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.70 + L[:-d] * 0.30) * g
    lp = signal.butter(2, 3400.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.90 + signal.sosfilt(lp, rl).astype(np.float32) * 0.36
    R = R * 0.90 + signal.sosfilt(lp, rr).astype(np.float32) * 0.36

    # Gentle fade in (2s) / fade out (4.5s) + soft limiter + normalize
    fi, fo = int(2.0 * SR), int(4.5 * SR)
    L[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    L, R = np.tanh(L * 1.25), np.tanh(R * 1.25)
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
