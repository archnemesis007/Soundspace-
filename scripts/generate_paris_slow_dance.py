#!/usr/bin/env python3
"""
Vibrant, complex Parisian grand-ballroom waltz (upgraded from slow minimal v1):
  downloads/11_paris_slow_dance.mp3 (2:15, 192 kbps MP3, ~3.1 MB)

Layers:
  - Full bright grand piano (rich chords + sweeping runs & arpeggios)
  - Crisp flute/violin duet counter-melody
  - Lush orchestral strings + warm bassline swells
  - Sparkling music-box & harp cascades
  - Light waltz percussion (soft kick on 1, delicate tambourine/shaker on 2 & 3)
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 135.0  # 2:15
TOTAL = int(SR * DURATION)
BPM = 102.0
BEAT = 60.0 / BPM
BAR = BEAT * 3.0
RNG = np.random.default_rng(3030)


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


def grand_piano(freq: float, dur: float, vel: float = 0.72) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 150.0)) * np.exp(-t * (0.95 + freq / 780.0))
    s = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.44 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.8)
        + 0.20 * np.sin(2 * np.pi * freq * 3.002 * t) * np.exp(-t * 3.0)
        + 0.08 * np.sin(2 * np.pi * freq * 4.005 * t) * np.exp(-t * 4.5)
    )
    fade = min(int(SR * 0.06), n // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return (s * env * vel * 0.21).astype(np.float32)


def sparkle_bell(freq: float, dur: float = 1.8, vel: float = 0.55) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 300.0)) * np.exp(-t * 2.6)
    s = (
        0.80 * np.sin(2 * np.pi * freq * t)
        + 0.40 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 4.0)
        + 0.18 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 6.5)
    )
    return (s * env * vel * 0.13).astype(np.float32)


def lush_string(freq: float, dur: float, vel: float = 0.55) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.35), n // 3), min(int(SR * 0.50), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.005 * np.clip((t - 0.18) / 0.45, 0, 1) * np.sin(2 * np.pi * 5.2 * t)
    ph1 = 2 * np.pi * np.cumsum(freq * vib) / SR
    ph2 = 2 * np.pi * np.cumsum(freq * 1.003 * vib) / SR
    raw = 0.55 * np.sin(ph1) + 0.35 * np.sin(ph2) + 0.25 * np.sin(2 * ph1) + 0.12 * np.sin(3 * ph1)
    sos = signal.butter(2, min(SR / 2 - 200.0, max(1400.0, freq * 4.2)) / (SR / 2), btype="lowpass", output="sos")
    return (signal.sosfilt(sos, raw).astype(np.float32) * env * vel * 0.16).astype(np.float32)


def bright_flute(freq: float, dur: float, vel: float = 0.72) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.06), n // 3), min(int(SR * 0.12), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.0055 * np.clip((t - 0.1) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.4 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    s = 0.90 * np.sin(ph) + 0.34 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
    return (s * env * vel * 0.16).astype(np.float32)


def soft_kick() -> np.ndarray:
    n = int(SR * 0.20)
    t = np.arange(n, dtype=np.float32) / SR
    f = 52.0 + 75.0 * np.exp(-t * 32.0)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 16.0) * 0.26).astype(np.float32)


def tamb_shimmer() -> np.ndarray:
    n = int(SR * 0.09)
    t = np.arange(n, dtype=np.float32) / SR
    sos = signal.butter(2, 6200.0 / (SR / 2), btype="highpass", output="sos")
    f = signal.sosfilt(sos, RNG.normal(0, 1, n).astype(np.float32)).astype(np.float32)
    return (f * np.exp(-t * 32.0) * 0.065).astype(np.float32)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    out_path = os.path.join("downloads", "11_paris_slow_dance.mp3")
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    kick = soft_kick()
    tamb = tamb_shimmer()

    # Vibrant F major -> Dm -> Bb -> C7 -> Gm7 -> A7 -> Dm -> Bb -> C9 -> F
    # (bass, [chord notes], main melody [(freq, beat_off, dur)], counter melody)
    verse = [
        (174.61, [261.63, 349.23, 440.00, 523.25], [(523.25, 0.0, 1.0), (659.25, 1.0, 0.5), (587.33, 1.5, 0.5), (698.46, 2.0, 1.0)], 440.00),
        (146.83, [220.00, 293.66, 349.23, 440.00], [(659.25, 0.0, 1.0), (587.33, 1.0, 0.5), (523.25, 1.5, 0.5), (587.33, 2.0, 1.0)], 392.00),
        (116.54, [233.08, 293.66, 349.23, 466.16], [(523.25, 0.0, 0.75), (587.33, 0.75, 0.75), (698.46, 1.5, 1.5)], 349.23),
        (130.81, [261.63, 329.63, 392.00, 466.16], [(659.25, 0.0, 1.0), (587.33, 1.0, 1.0), (523.25, 2.0, 1.0)], 329.63),
    ]
    chorus = [
        (196.00, [293.66, 349.23, 466.16, 587.33], [(783.99, 0.0, 1.0), (698.46, 1.0, 0.5), (659.25, 1.5, 0.5), (587.33, 2.0, 1.0)], 466.16),
        (130.81, [261.63, 329.63, 466.16, 523.25], [(659.25, 0.0, 0.75), (783.99, 0.75, 0.75), (880.00, 1.5, 1.5)], 392.00),
        (174.61, [261.63, 349.23, 440.00, 698.46], [(1046.50, 0.0, 1.0), (880.00, 1.0, 1.0), (783.99, 2.0, 1.0)], 523.25),
        (146.83, [220.00, 293.66, 440.00, 587.33], [(698.46, 0.0, 1.0), (659.25, 1.0, 0.5), (587.33, 1.5, 0.5), (523.25, 2.0, 1.0)], 440.00),
    ]

    total_bars = int((DURATION - 3.5) / BAR)
    for bar in range(total_bars):
        t0 = 0.4 + bar * BAR
        prog = bar / max(1, total_bars)
        in_chorus = (0.30 <= prog < 0.58) or (0.70 <= prog < 0.94)
        sec = chorus if in_chorus else verse
        bass, ch, mel, counter_f = sec[bar % len(sec)]

        # Dynamic lively stereo sway
        sway = float(np.sin(bar * 0.68) * 0.80)

        # Light ballroom waltz percussion (beat 1 soft kick, beats 2 & 3 shimmer)
        if prog >= 0.08 and prog < 0.95:
            add_stereo(L, R, kick, t0, 0.0)
            add_stereo(L, R, tamb, t0 + 1.0 * BEAT, -0.58)
            add_stereo(L, R, tamb, t0 + 2.0 * BEAT, 0.58)

        # Rich sweeping piano arpeggio across all 6 eighth-notes of the bar
        arp_notes = [bass] + ch + [ch[-1] * 2.0]
        direction = 1 if bar % 2 == 0 else -1
        for i, af in enumerate(arp_notes):
            p = direction * (-0.75 + (i / (len(arp_notes) - 1)) * 1.5)
            add_stereo(L, R, grand_piano(af, BEAT * (1.8 if i == 0 else 1.2), 0.62 + (0.12 if i == 0 else 0.0)), t0 + i * (0.5 * BEAT), p)

        # Crisp melody (piano + bright flute doubling / trading lines)
        for mf, off, db in mel:
            mt = t0 + off * BEAT
            add_stereo(L, R, grand_piano(mf, db * BEAT * 1.25, 0.78), mt, sway * 0.7, -sway * 0.35)
            if in_chorus or bar % 2 == 1:
                add_stereo(L, R, bright_flute(mf, db * BEAT * 1.15, 0.70), mt, -sway * 0.6, sway * 0.6)
            if prog >= 0.20:
                add_stereo(L, R, sparkle_bell(mf * 2.0, 1.5, 0.45), mt + 0.04, -sway * 0.85, sway * 0.75)

        # Counter-melody & lush orchestral string swell
        if prog >= 0.14:
            sv = 0.68 if in_chorus else 0.44
            add_stereo(L, R, lush_string(ch[0], BAR * 1.05, sv * 0.8), t0, -0.78, 0.2)
            add_stereo(L, R, lush_string(ch[2], BAR * 1.05, sv), t0, 0.78, -0.2)
            add_stereo(L, R, lush_string(counter_f, BAR * 0.9, sv * 0.72), t0 + 0.5 * BEAT, sway * 0.5, -sway * 0.5)

    # Grand sparkling finale chord
    tf = 0.4 + total_bars * BAR - 1.0
    for i, f in enumerate([174.61, 261.63, 349.23, 440.00, 523.25, 698.46, 1046.50]):
        pan = -0.82 + (i / 6) * 1.64
        add_stereo(L, R, grand_piano(f, 4.5, 0.70), tf + i * 0.08, pan)
        if i >= 3:
            add_stereo(L, R, sparkle_bell(f, 3.0, 0.55), tf + 0.25 + i * 0.10, -pan)

    # Crisp wide ballroom stereo reverb
    taps_l = [(0.071, 0.26), (0.137, 0.19), (0.229, 0.13)]
    taps_r = [(0.089, 0.25), (0.157, 0.18), (0.251, 0.13)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.72 + R[:-d] * 0.28) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.72 + L[:-d] * 0.28) * g
    lp = signal.butter(2, 4200.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.92 + signal.sosfilt(lp, rl).astype(np.float32) * 0.30
    R = R * 0.92 + signal.sosfilt(lp, rr).astype(np.float32) * 0.30

    # Clean fade in (1.2s) / fade out (3.5s) + soft limiter + normalize
    fi, fo = int(1.2 * SR), int(3.5 * SR)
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
