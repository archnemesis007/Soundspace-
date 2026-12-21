#!/usr/bin/env python3
"""
Generate 5 original, spatialized (Dolby Atmos-inspired stereo movement)
piano soundtracks encoded directly to 192 kbps MP3 in downloads/.
No raw WAV files are written to disk.

Tracks (~90s each, ~2.1 MB each at 192 kbps stereo 44.1 kHz):
  1. 01_moonlight_nocturne.mp3  - Inspired by Beethoven / Chopin Nocturne
  2. 02_amelie_waltz.mp3        - Inspired by Yann Tiersen French Waltz
  3. 03_interstellar_cosmos.mp3 - Inspired by Hans Zimmer Cosmic Cinema
  4. 04_river_sunrise.mp3       - Inspired by Yiruma Modern Romantic Piano
  5. 05_gymnopedie_rain.mp3     - Inspired by Erik Satie + Peaceful Rain
"""

import os
import numpy as np
from scipy import signal
import lameenc

SR = 44100
DURATION = 90.0  # 1.5 min per track (rich, compact ~2.1 MB each at 192 kbps)
TOTAL = int(SR * DURATION)
RNG = np.random.default_rng(2026)

N = {
    "A1": 55.00, "B1": 61.74, "C2": 65.41, "D2": 73.42, "E2": 82.41, "F2": 87.31, "G2": 98.00,
    "A2": 110.00, "B2": 123.47, "C3": 130.81, "Cs3": 138.59, "D3": 146.83, "E3": 164.81, "F3": 174.61,
    "Fs3": 185.00, "G3": 196.00, "Gs3": 207.65, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "Cs4": 277.18, "D4": 293.66, "E4": 329.63, "F4": 349.23, "Fs4": 369.99,
    "G4": 392.00, "Gs4": 415.30, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "Cs5": 554.37, "D5": 587.33, "E5": 659.25, "F5": 698.46, "Fs5": 739.99,
    "G5": 783.99, "Gs5": 830.61, "A5": 880.00, "B5": 987.77,
    "C6": 1046.50,
}


def piano_note(freq: float, dur: float, vel: float = 0.7, bright: float = 1.0) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    att = 1.0 - np.exp(-t * 110.0)
    decay = 0.85 + (freq / 650.0) * 1.15
    env = att * np.exp(-t * decay)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + (0.38 * bright) * np.sin(2 * np.pi * freq * 2.0012 * t) * np.exp(-t * 1.7)
        + (0.16 * bright) * np.sin(2 * np.pi * freq * 3.003 * t) * np.exp(-t * 2.9)
        + (0.06 * bright) * np.sin(2 * np.pi * freq * 4.006 * t) * np.exp(-t * 4.3)
    )
    fade = min(int(SR * 0.08), n // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return (sig * env * vel * 0.24).astype(np.float32)


def add_moving_stereo(L: np.ndarray, R: np.ndarray, mono: np.ndarray, start_s: float, pan0: float, pan1: float | None = None) -> None:
    idx = int(start_s * SR)
    if idx >= TOTAL:
        return
    end = min(TOTAL, idx + len(mono))
    seg = mono[: end - idx]
    if pan1 is None or abs(pan1 - pan0) < 1e-3:
        angle = (np.clip(pan0, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(angle)
        R[idx:end] += seg * np.sin(angle)
    else:
        p = np.linspace(np.clip(pan0, -1.0, 1.0), np.clip(pan1, -1.0, 1.0), len(seg), dtype=np.float32)
        angle = (p + 1.0) * (np.pi / 4.0)
        L[idx:end] += seg * np.cos(angle)
        R[idx:end] += seg * np.sin(angle)


def spatial_reverb(L: np.ndarray, R: np.ndarray, wet: float = 0.34, cutoff: float = 3400.0) -> tuple[np.ndarray, np.ndarray]:
    taps_l = [(0.071, 0.30), (0.131, 0.23), (0.223, 0.17), (0.353, 0.12), (0.491, 0.08)]
    taps_r = [(0.089, 0.29), (0.149, 0.22), (0.251, 0.16), (0.389, 0.11), (0.547, 0.08)]
    rl = np.zeros_like(L)
    rr = np.zeros_like(R)
    for d_s, g in taps_l:
        d = int(d_s * SR)
        rl[d:] += (L[:-d] * 0.68 + R[:-d] * 0.32) * g
    for d_s, g in taps_r:
        d = int(d_s * SR)
        rr[d:] += (R[:-d] * 0.68 + L[:-d] * 0.32) * g
    sos = signal.butter(2, cutoff / (SR / 2), btype="lowpass", output="sos")
    rl = signal.sosfilt(sos, rl).astype(np.float32)
    rr = signal.sosfilt(sos, rr).astype(np.float32)
    return L * (1.0 - wet * 0.22) + rl * wet, R * (1.0 - wet * 0.22) + rr * wet


def finalize_and_save_mp3(L: np.ndarray, R: np.ndarray, out_path: str) -> None:
    fi = int(2.5 * SR)
    fo = int(5.0 * SR)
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
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    data = enc.encode(pcm.tobytes()) + enc.flush()
    with open(out_path, "wb") as f:
        f.write(data)
    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Saved {out_path} ({mb:.2f} MB, 192 kbps MP3)")


def track_1_moonlight_nocturne(out_path: str) -> None:
    """Slow C#m nocturne with wide gliding left-to-right arpeggios."""
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    progs = [
        (["Cs3", "Gs3", "Cs4", "E4", "Gs4"], "Gs4"),
        (["B2", "Gs3", "B3", "E4", "Gs4"], "A4"),
        (["A2", "E3", "A3", "Cs4", "E4"], "Gs4"),
        (["Fs3", "A3", "Cs4", "Fs4", "A4"], "E4"),
    ]
    t = 0.5
    bar = 0
    while t < DURATION - 4.0:
        chord, mel = progs[bar % len(progs)]
        sweep = np.sin(bar * 0.65) * 0.85
        for i, note in enumerate(chord):
            p0 = float(np.clip(-0.7 + i * 0.35 + sweep * 0.25, -0.95, 0.95))
            p1 = float(np.clip(p0 + (-0.3 if bar % 2 else 0.3), -0.95, 0.95))
            add_moving_stereo(L, R, piano_note(N[note], 5.6, 0.58 + i * 0.04, 0.72), t + i * 0.55, p0, p1)
        if bar % 2 == 1:
            add_moving_stereo(L, R, piano_note(N[mel], 5.0, 0.82, 0.88), t + 1.2, -sweep * 0.8, sweep * 0.8)
        t += 4.2
        bar += 1
    L, R = spatial_reverb(L, R, wet=0.42, cutoff=2800.0)
    finalize_and_save_mp3(L, R, out_path)


def track_2_amelie_waltz(out_path: str) -> None:
    """Bright 3/4 French waltz with playful orbiting upper notes."""
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    progs = [
        ("D3", ["Fs3", "A3", "D4"], ["Fs5", "E5", "D5"]),
        ("B2", ["D3", "Fs3", "B3"], ["D5", "E5", "Fs5"]),
        ("G2", ["B2", "D3", "G3"], ["G5", "Fs5", "E5"]),
        ("A2", ["Cs3", "E3", "A3"], ["E5", "Cs5", "A4"]),
    ]
    t = 0.4
    beat = 0.58
    bar = 0
    while t < DURATION - 3.5:
        bass, ch, mel = progs[bar % len(progs)]
        side = np.sin(bar * 0.85) * 0.75
        add_moving_stereo(L, R, piano_note(N[bass], 2.2, 0.75, 0.85), t, -0.35)
        for k in (1, 2):
            for n in ch:
                add_moving_stereo(L, R, piano_note(N[n], 1.1, 0.45, 0.95), t + k * beat, side * 0.6)
        for j, m in enumerate(mel):
            pan = float(np.sin((bar * 3 + j) * 0.55) * 0.88)
            add_moving_stereo(L, R, piano_note(N[m], 1.8, 0.72, 1.18), t + j * beat, pan, -pan * 0.4)
        t += beat * 3
        bar += 1
    L, R = spatial_reverb(L, R, wet=0.28, cutoff=4200.0)
    finalize_and_save_mp3(L, R, out_path)


def track_3_interstellar_cosmos(out_path: str) -> None:
    """Deep swelling pad + hypnotic side-to-side crystalline piano ostinato."""
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    t_full = np.arange(TOTAL, dtype=np.float32) / SR
    # Deep slow evolving organ-like pad
    pad_l = (0.45 * np.sin(2 * np.pi * N["A1"] * t_full) + 0.35 * np.sin(2 * np.pi * N["E2"] * t_full) + 0.2 * np.sin(2 * np.pi * N["A2"] * t_full))
    pad_r = (0.45 * np.sin(2 * np.pi * N["A1"] * t_full * 1.001) + 0.35 * np.sin(2 * np.pi * N["E2"] * t_full * 0.999) + 0.2 * np.sin(2 * np.pi * N["B2"] * t_full))
    swell = 0.055 * (0.55 + 0.45 * np.sin(2 * np.pi * 0.045 * t_full))
    L += pad_l * swell
    R += pad_r * swell

    cycles = [
        ["A3", "E4", "A4", "E4", "C5", "E4"],
        ["F3", "C4", "F4", "C4", "A4", "C4"],
        ["G3", "D4", "G4", "D4", "B4", "D4"],
        ["E3", "B3", "E4", "B3", "G4", "B3"],
    ]
    t = 0.5
    idx = 0
    while t < DURATION - 3.0:
        pat = cycles[(idx // 4) % len(cycles)]
        for k, note in enumerate(pat):
            pan = float(np.sin((idx * 6 + k) * 0.28) * 0.92)
            vel = 0.55 + 0.28 * np.sin(t / DURATION * np.pi)
            add_moving_stereo(L, R, piano_note(N[note], 2.4, vel, 1.05), t + k * 0.34, pan, -pan * 0.25)
        t += 2.04
        idx += 1
    L, R = spatial_reverb(L, R, wet=0.45, cutoff=3600.0)
    finalize_and_save_mp3(L, R, out_path)


def track_4_river_sunrise(out_path: str) -> None:
    """Flowing romantic major-7th arpeggios with gentle stereo cascades."""
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    progs = [
        ["A2", "E3", "A3", "Cs4", "E4", "A4", "Cs5", "E5"],
        ["E2", "B2", "E3", "Gs3", "B3", "E4", "Gs4", "B4"],
        ["Fs2" if "Fs2" in N else "D2", "A2", "D3", "Fs3", "A3", "D4", "Fs4", "A4"],
        ["D2", "A2", "D3", "Fs3", "A3", "Cs4", "E4", "A4"],
    ]
    t = 0.4
    bar = 0
    while t < DURATION - 3.5:
        arp = progs[bar % len(progs)]
        direction = 1 if bar % 2 == 0 else -1
        for i, note in enumerate(arp):
            p = direction * (-0.82 + (i / (len(arp) - 1)) * 1.64)
            add_moving_stereo(L, R, piano_note(N[note], 3.6, 0.58 + (i % 3) * 0.08, 0.98), t + i * 0.30, p, p * 0.6)
        t += 2.7
        bar += 1
    L, R = spatial_reverb(L, R, wet=0.36, cutoff=3800.0)
    finalize_and_save_mp3(L, R, out_path)


def track_5_gymnopedie_rain(out_path: str) -> None:
    """Minimalist floating chords enveloped in soft stereo rain."""
    L = np.zeros(TOTAL, dtype=np.float32)
    R = np.zeros(TOTAL, dtype=np.float32)
    # Soft stereo pink-ish rain bed
    sos = signal.butter(2, [450.0 / (SR / 2), 4200.0 / (SR / 2)], btype="bandpass", output="sos")
    rain_l = signal.sosfilt(sos, RNG.normal(0.0, 1.0, TOTAL).astype(np.float32)) * 0.022
    rain_r = signal.sosfilt(sos, RNG.normal(0.0, 1.0, TOTAL).astype(np.float32)) * 0.022
    L += rain_l
    R += rain_r

    chords = [
        (["G3", "B3", "D4", "Fs4"], "G2", "Fs5"),
        (["D3", "Fs3", "A3", "Cs4"], "D2", "E5"),
        (["E3", "G3", "B3", "D4"], "E2", "B4"),
        (["C3", "E3", "G3", "B3"], "C2", "A4"),
    ]
    t = 0.8
    bar = 0
    while t < DURATION - 5.0:
        ch, bass, top = chords[bar % len(chords)]
        drift = float(np.sin(bar * 0.7) * 0.75)
        add_moving_stereo(L, R, piano_note(N[bass], 6.0, 0.70, 0.65), t, -drift * 0.45, drift * 0.45)
        for i, note in enumerate(ch):
            pan = float(np.clip(-0.55 + i * 0.36 + drift * 0.25, -0.9, 0.9))
            add_moving_stereo(L, R, piano_note(N[note], 5.4, 0.56, 0.70), t + 0.9 + i * 0.06, pan)
        add_moving_stereo(L, R, piano_note(N[top], 4.8, 0.68, 0.82), t + 2.4, -drift, drift)
        t += 4.6
        bar += 1
    L, R = spatial_reverb(L, R, wet=0.40, cutoff=2600.0)
    finalize_and_save_mp3(L, R, out_path)


def main() -> None:
    os.makedirs("downloads", exist_ok=True)
    tracks = [
        ("01_moonlight_nocturne.mp3", track_1_moonlight_nocturne),
        ("02_amelie_waltz.mp3", track_2_amelie_waltz),
        ("03_interstellar_cosmos.mp3", track_3_interstellar_cosmos),
        ("04_river_sunrise.mp3", track_4_river_sunrise),
        ("05_gymnopedie_rain.mp3", track_5_gymnopedie_rain),
    ]
    for fname, fn in tracks:
        print(f"Generating {fname}...")
        fn(os.path.join("downloads", fname))


if __name__ == "__main__":
    main()
