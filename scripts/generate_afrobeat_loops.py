#!/usr/bin/env python3
"""
Generate 2 compact, seamless-feeling, non-repetitive (~2.5 min, ~3.4 MB each at
192 kbps MP3) slow-paced mesmerizing Afrobeat tracks with evolving sections:
  - downloads/07_afrobeat_flute_loop.mp3   (trimmed & evolving replacement)
  - downloads/08_afrobeat_horizon_loop.mp3 (new distinct groove, brighter mood)

Each track flows through distinct sections: Intro -> Groove -> Flute Solo ->
Bell Breakdown -> Full Climax -> Smooth Outro for effortless looping.
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 150.0  # 2.5 minutes => ~3.43 MB at 192 kbps MP3 (under 4 MB)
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


def kick_tone() -> np.ndarray:
    n = int(SR * 0.24)
    t = np.arange(n, dtype=np.float32) / SR
    f = 48.0 + 82.0 * np.exp(-t * 28.0)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14.0) * 0.34).astype(np.float32)


def rim_tone(rng) -> np.ndarray:
    n = int(SR * 0.06)
    t = np.arange(n, dtype=np.float32) / SR
    return ((np.sin(2 * np.pi * 890.0 * t) * np.exp(-t * 90.0) + rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 140.0) * 0.35) * 0.14).astype(np.float32)


def shaker_tone(rng) -> np.ndarray:
    n = int(SR * 0.07)
    t = np.arange(n, dtype=np.float32) / SR
    sos = signal.butter(2, 5200.0 / (SR / 2), btype="highpass", output="sos")
    f = signal.sosfilt(sos, rng.normal(0, 1, n).astype(np.float32)).astype(np.float32)
    return (f * (np.sin(np.pi * t / (n / SR)) ** 2) * 0.07).astype(np.float32)


def neckband_bell(base_hz: float) -> np.ndarray:
    n = int(SR * 0.42)
    t = np.arange(n, dtype=np.float32) / SR
    s = (
        0.55 * np.sin(2 * np.pi * base_hz * t) * np.exp(-t * 9.5)
        + 0.32 * np.sin(2 * np.pi * (base_hz * 1.48) * t) * np.exp(-t * 12.0)
        + 0.18 * np.sin(2 * np.pi * (base_hz * 2.13) * t) * np.exp(-t * 16.0)
    )
    return (s * 0.075).astype(np.float32)


def piano(freq: float, dur: float, vel: float = 0.7) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    env = (1.0 - np.exp(-t * 120.0)) * np.exp(-t * (1.15 + freq / 780.0))
    s = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.38 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.9)
        + 0.15 * np.sin(2 * np.pi * freq * 3.003 * t) * np.exp(-t * 3.1)
    )
    return (s * env * vel * 0.21).astype(np.float32)


def sharp_flute(freq: float, dur: float, vel: float, rng) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att, rel = min(int(SR * 0.08), n // 3), min(int(SR * 0.18), n // 2)
    env = np.ones(n, dtype=np.float32)
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))
    vib = 1.0 + 0.006 * np.clip((t - 0.12) / 0.35, 0.0, 1.0) * np.sin(2 * np.pi * 5.2 * t)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    tone = 0.92 * np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.14 * np.sin(3 * ph)
    lo, hi = max(400.0, freq * 0.9) / (SR / 2), min(SR / 2 - 300.0, freq * 2.8) / (SR / 2)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    breath = signal.sosfilt(sos, rng.normal(0, 1, n).astype(np.float32)).astype(np.float32) * 0.16
    return ((tone * 0.85 + breath) * env * vel * 0.19).astype(np.float32)


def encode_mp3(L: np.ndarray, R: np.ndarray, out_path: str) -> None:
    taps_l = [(0.079, 0.26), (0.151, 0.19), (0.263, 0.13)]
    taps_r = [(0.097, 0.25), (0.173, 0.18), (0.281, 0.13)]
    rl, rr = np.zeros_like(L), np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.7 + R[:-d] * 0.3) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.7 + L[:-d] * 0.3) * g
    lp = signal.butter(2, 3600.0 / (SR / 2), btype="lowpass", output="sos")
    L = L * 0.92 + signal.sosfilt(lp, rl).astype(np.float32) * 0.32
    R = R * 0.92 + signal.sosfilt(lp, rr).astype(np.float32) * 0.32

    # Smooth 2s loop-friendly fade in/out
    fi, fo = int(2.0 * SR), int(3.0 * SR)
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
    print(f"Saved {out_path} ({DURATION/60:.2f} min, {mb:.2f} MB, 192 kbps MP3)")


def build_track(out_path: str, bpm: float, seed: int, chords: list, melodies: list, bell_hz: float) -> None:
    rng = np.random.default_rng(seed)
    L, R = np.zeros(TOTAL, dtype=np.float32), np.zeros(TOTAL, dtype=np.float32)
    beat = 60.0 / bpm
    bar_len = beat * 4.0
    kick, rim, shaker = kick_tone(), rim_tone(rng), shaker_tone(rng)
    b1, b2 = neckband_bell(bell_hz), neckband_bell(bell_hz * 0.84)

    n_bars = int(DURATION / bar_len)
    for bar in range(n_bars):
        t0 = bar * bar_len
        if t0 >= DURATION - 2.5:
            break
        prog = bar / max(1, n_bars)
        # Distinct evolving sections:
        # 0.00-0.14 Intro (piano + soft bells)
        # 0.14-0.42 Groove (full beat + piano)
        # 0.42-0.60 Breakdown (light percussion + bells + flute)
        # 0.60-0.86 Climax (full groove + flute + lush chords)
        # 0.86-1.00 Smooth Outro
        in_groove = 0.14 <= prog < 0.42 or 0.60 <= prog < 0.88
        in_break = 0.42 <= prog < 0.60
        bass_hz, ch_hz = chords[bar % len(chords)]

        if in_groove:
            add_stereo(L, R, kick, t0 + 0.0 * beat, 0.0)
            add_stereo(L, R, kick, t0 + 1.5 * beat, 0.0)
            add_stereo(L, R, kick, t0 + 3.0 * beat, 0.0)
            add_stereo(L, R, rim, t0 + 1.25 * beat, 0.35)
            add_stereo(L, R, rim, t0 + 2.75 * beat, -0.35)
        if in_groove or in_break:
            for s in range(8):
                add_stereo(L, R, shaker, t0 + s * 0.5 * beat, -0.68 if s % 2 == 0 else 0.68)

        # Tingling neckband bells moving around the room
        bp = float(np.sin(bar * 0.72) * 0.88)
        add_stereo(L, R, b1, t0 + (0.75 if bar % 2 == 0 else 1.75) * beat, bp)
        if in_break or prog >= 0.60:
            add_stereo(L, R, b2, t0 + (2.5 if bar % 2 == 0 else 3.25) * beat, -bp)

        # Piano voicings
        add_stereo(L, R, piano(bass_hz, bar_len * 0.9, 0.65), t0, -0.2, 0.2)
        for i, f in enumerate(ch_hz):
            p = -0.58 + (i / max(1, len(ch_hz) - 1)) * 1.16
            add_stereo(L, R, piano(f, 2.3, 0.50 if in_break else 0.58), t0 + i * 0.04, p)
            if in_groove and bar % 2 == 1:
                add_stereo(L, R, piano(f, 1.3, 0.42), t0 + 2.5 * beat, -p * 0.85)

        # Sharp flute melody entering in groove/breakdown/climax with evolving phrases
        if 0.20 <= prog < 0.90 and bar % 2 == 0:
            mel = melodies[(bar // 2) % len(melodies)]
            ps = float(np.sin(bar * 0.55) * 0.85)
            pe = -ps * 0.75
            cur = t0 + 0.25 * beat
            for f, b in mel:
                if f is not None:
                    add_stereo(L, R, sharp_flute(f, b * beat * 1.05, 0.80, rng), cur, ps, pe)
                cur += b * beat

    encode_mp3(L, R, out_path)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    # Track 1: Trimmed evolving Am Afrobeat
    build_track(
        os.path.join("downloads", "07_afrobeat_flute_loop.mp3"),
        bpm=92.0,
        seed=9201,
        chords=[
            (110.00, [261.63, 329.63, 392.00, 493.88]),  # Am9
            (87.31,  [220.00, 261.63, 329.63, 392.00]),  # Fmaj9
            (73.42,  [174.61, 220.00, 261.63, 329.63]),  # Dm9
            (82.41,  [196.00, 246.94, 293.66, 392.00]),  # Em7
        ],
        melodies=[
            [(659.25, 0.75), (783.99, 0.5), (880.00, 1.25), (783.99, 0.5), (659.25, 1.0)],
            [(880.00, 0.5), (783.99, 0.5), (659.25, 0.75), (587.33, 0.75), (523.25, 1.0)],
            [(523.25, 0.5), (587.33, 0.5), (659.25, 1.0), (783.99, 0.75), (659.25, 0.75)],
            [(783.99, 0.75), (659.25, 0.5), (587.33, 0.5), (523.25, 0.75), (440.00, 1.25)],
        ],
        bell_hz=1680.0,
    )
    # Track 2: Distinct brighter Em Afrobeat Horizon
    build_track(
        os.path.join("downloads", "08_afrobeat_horizon_loop.mp3"),
        bpm=96.0,
        seed=9602,
        chords=[
            (82.41,  [246.94, 293.66, 392.00, 493.88]),  # Em7
            (65.41,  [196.00, 246.94, 329.63, 392.00]),  # Cmaj7
            (98.00,  [246.94, 293.66, 369.99, 440.00]),  # Gmaj9
            (73.42,  [220.00, 293.66, 369.99, 493.88]),  # D6
        ],
        melodies=[
            [(783.99, 0.5), (987.77, 0.75), (880.00, 0.75), (739.99, 1.0), (659.25, 1.0)],
            [(659.25, 0.75), (739.99, 0.5), (783.99, 1.0), (880.00, 0.75), (783.99, 0.75)],
            [(987.77, 0.5), (880.00, 0.5), (783.99, 0.75), (659.25, 1.0), (587.33, 1.0)],
            [(739.99, 0.75), (659.25, 0.75), (587.33, 0.5), (493.88, 1.25)],
        ],
        bell_hz=1920.0,
    )


if __name__ == "__main__":
    main()
