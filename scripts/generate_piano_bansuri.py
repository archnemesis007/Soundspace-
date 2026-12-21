#!/usr/bin/env python3
"""
Generate a 10-minute stereo Piano + Bansuri (bamboo flute) ambient soundtrack
in Raga Yaman (C Lydian: C, D, E, F#, G, A, B).

Output: output/piano_bansuri_10min.wav (44.1 kHz, 16-bit stereo, 600 seconds)
Not committed to git (output/ is gitignored).
"""

import os
import wave
import numpy as np
from scipy import signal

SR = 44100
DURATION = 600.0  # 10 minutes
TOTAL_SAMPLES = int(SR * DURATION)
RNG = np.random.default_rng(42)

# Raga Yaman frequencies (Hz), base Sa = C4
NOTE_HZ = {
    "C2": 65.41, "G2": 98.00,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "Fs3": 185.00, "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "Fs4": 369.99, "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "Fs5": 739.99, "G5": 783.99, "A5": 880.00, "B5": 987.77,
    "C6": 1046.50,
}

# Piano chord voicings (warm Lydian / Yaman progressions)
CHORDS = [
    ["C3", "G3", "B3", "E4", "G4"],     # Cmaj7
    ["G2", "D3", "Fs3", "B3", "D4"],    # Gmaj7
    ["A2" if "A2" in NOTE_HZ else "C3", "E3", "G3", "B3", "E4"],  # Am9-ish / Em/C
    ["D3", "A3", "C4", "Fs4", "A4"],    # D7 (Lydian glow)
    ["E3", "B3", "D4", "G4", "B4"],     # Em7
    ["C3", "G3", "D4", "E4", "B4"],     # Cmaj9
]

# Bansuri melodic phrases (list of (note, duration_sec) tuples; None = rest)
PHRASES = [
    [("E4", 2.6), ("Fs4", 1.8), ("G4", 3.2), ("E4", 2.0), ("D4", 3.0), (None, 2.2)],
    [("G4", 2.4), ("A4", 1.9), ("B4", 3.4), ("C5", 2.8), ("B4", 1.8), ("G4", 3.0), (None, 2.4)],
    [("D4", 2.2), ("E4", 2.0), ("Fs4", 2.5), ("A4", 2.6), ("G4", 3.4), (None, 2.6)],
    [("B4", 2.2), ("C5", 2.0), ("D5", 3.2), ("E5", 2.6), ("D5", 2.0), ("B4", 2.6), ("G4", 2.8), (None, 2.8)],
    [("E5", 2.4), ("D5", 1.8), ("B4", 2.6), ("A4", 2.0), ("G4", 2.8), ("Fs4", 2.0), ("E4", 3.2), (None, 2.8)],
    [("C5", 2.8), ("B4", 2.2), ("G4", 2.5), ("E4", 2.5), ("D4", 2.2), ("C4", 4.0), (None, 3.0)],
]


def synth_piano_note(freq: float, dur: float, vel: float = 0.7) -> np.ndarray:
    """Warm felt-piano tone with subtle inharmonicity and soft attack."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    # Soft hammer attack
    attack = 1.0 - np.exp(-t * 95.0)
    # Slightly warmer decay for lower notes
    decay_rate = 0.75 + (freq / 700.0) * 1.15
    env = attack * np.exp(-t * decay_rate)

    # Felt piano harmonics (gentle upper partials)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.36 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t * 1.6)
        + 0.14 * np.sin(2 * np.pi * freq * 3.003 * t) * np.exp(-t * 2.8)
        + 0.05 * np.sin(2 * np.pi * freq * 4.006 * t) * np.exp(-t * 4.2)
    )
    # Smooth fade-out at tail to prevent clicks
    fade = min(int(SR * 0.08), n // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

    return (sig * env * vel * 0.22).astype(np.float32)


def synth_bansuri_note(freq: float, dur: float, vel: float = 0.75) -> np.ndarray:
    """Expressive bamboo flute note with breath noise and gentle vibrato."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR

    # Natural breath envelope
    att = min(int(SR * 0.28), n // 3)
    rel = min(int(SR * 0.45), n // 2)
    env = np.ones(n, dtype=np.float32)
    if att > 0:
        env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, att, dtype=np.float32))
    if rel > 0:
        env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, rel, dtype=np.float32))

    # Gentle vibrato that blooms after attack
    vib_depth = 0.0055 * np.clip((t - 0.25) / 0.6, 0.0, 1.0)
    vib = 1.0 + vib_depth * np.sin(2 * np.pi * 4.6 * t)
    phase = 2 * np.pi * np.cumsum(freq * vib) / SR

    flute = (
        1.00 * np.sin(phase)
        + 0.24 * np.sin(2.0 * phase)
        + 0.07 * np.sin(3.0 * phase)
    )

    # Subtle airy breath noise bandpass-filtered near note frequency
    noise = RNG.normal(0.0, 1.0, n).astype(np.float32)
    lo = max(200.0, freq * 0.7) / (SR / 2)
    hi = min(SR / 2 - 200.0, freq * 2.2) / (SR / 2)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    breath = signal.sosfilt(sos, noise).astype(np.float32) * 0.14

    return ((flute * 0.85 + breath) * env * vel * 0.20).astype(np.float32)


def add_stereo(mix_l: np.ndarray, mix_r: np.ndarray, mono: np.ndarray, start_s: float, pan: float) -> None:
    """Equal-power stereo pan placement."""
    idx = int(start_s * SR)
    if idx >= TOTAL_SAMPLES:
        return
    end = min(TOTAL_SAMPLES, idx + len(mono))
    seg = mono[: end - idx]
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
    mix_l[idx:end] += seg * np.cos(angle)
    mix_r[idx:end] += seg * np.sin(angle)


def apply_stereo_reverb(left: np.ndarray, right: np.ndarray, wet: float = 0.28) -> tuple[np.ndarray, np.ndarray]:
    """Lightweight lush stereo feedback-delay reverb suitable for long tracks."""
    taps_l = [(0.083, 0.28), (0.147, 0.21), (0.241, 0.16), (0.379, 0.12), (0.521, 0.08)]
    taps_r = [(0.097, 0.27), (0.163, 0.20), (0.269, 0.15), (0.409, 0.11), (0.563, 0.08)]

    rev_l = np.zeros_like(left)
    rev_r = np.zeros_like(right)

    for delay_s, gain in taps_l:
        d = int(delay_s * SR)
        if d < len(left):
            rev_l[d:] += (left[:-d] * 0.72 + right[:-d] * 0.28) * gain
    for delay_s, gain in taps_r:
        d = int(delay_s * SR)
        if d < len(right):
            rev_r[d:] += (right[:-d] * 0.72 + left[:-d] * 0.28) * gain

    # Gentle warm low-pass on reverb tail
    sos = signal.butter(2, 3200.0 / (SR / 2), btype="lowpass", output="sos")
    rev_l = signal.sosfilt(sos, rev_l).astype(np.float32)
    rev_r = signal.sosfilt(sos, rev_r).astype(np.float32)

    return left * (1.0 - wet * 0.25) + rev_l * wet, right * (1.0 - wet * 0.25) + rev_r * wet


def main() -> None:
    os.makedirs("output", exist_ok=True)
    out_path = os.path.join("output", "piano_bansuri_10min.wav")

    mix_l = np.zeros(TOTAL_SAMPLES, dtype=np.float32)
    mix_r = np.zeros(TOTAL_SAMPLES, dtype=np.float32)

    print("1/4 Rendering subtle tanpura drone (C2 + G2 + C3)...")
    t_full = np.arange(TOTAL_SAMPLES, dtype=np.float32) / SR
    drone = (
        0.55 * np.sin(2 * np.pi * NOTE_HZ["C2"] * t_full)
        + 0.30 * np.sin(2 * np.pi * NOTE_HZ["G2"] * t_full)
        + 0.15 * np.sin(2 * np.pi * NOTE_HZ["C3"] * t_full)
    )
    # Slow breathing amplitude modulation
    drone *= 0.032 * (0.75 + 0.25 * np.sin(2 * np.pi * 0.06 * t_full))
    mix_l += drone
    mix_r += drone

    print("2/4 Rendering soft felt piano arpeggios...")
    cursor = 0.0
    chord_idx = 0
    while cursor < DURATION - 4.0:
        chord = CHORDS[chord_idx % len(CHORDS)]
        chord_idx += 1
        # Spread notes softly across the bar
        for i, note in enumerate(chord):
            freq = NOTE_HZ[note]
            start = cursor + i * RNG.uniform(0.32, 0.52)
            dur = RNG.uniform(5.2, 7.8)
            vel = RNG.uniform(0.55, 0.82)
            # Low notes slightly left, high notes slightly right
            pan = -0.35 + (i / max(1, len(chord) - 1)) * 0.70
            tone = synth_piano_note(freq, dur, vel)
            add_stereo(mix_l, mix_r, tone, start, pan)
        cursor += RNG.uniform(5.8, 7.6)

    print("3/4 Rendering expressive bansuri melody...")
    cursor = 3.5  # Let piano establish the mood first
    phrase_idx = 0
    while cursor < DURATION - 6.0:
        phrase = PHRASES[phrase_idx % len(PHRASES)]
        phrase_idx += 1
        pan = float(RNG.uniform(-0.22, 0.22))
        for note, dur in phrase:
            if cursor >= DURATION - 4.0:
                break
            if note is not None:
                freq = NOTE_HZ[note]
                vel = RNG.uniform(0.62, 0.88)
                tone = synth_bansuri_note(freq, dur * 1.08, vel)
                add_stereo(mix_l, mix_r, tone, cursor, pan)
            cursor += dur
        # Pause between phrases for natural breathing
        cursor += RNG.uniform(1.8, 3.6)

    print("4/4 Applying stereo reverb, limiter, fades, and writing WAV...")
    mix_l, mix_r = apply_stereo_reverb(mix_l, mix_r, wet=0.30)

    # Gentle master fade-in (5s) and fade-out (8s)
    fi = int(5.0 * SR)
    fo = int(8.0 * SR)
    fade_in = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    fade_out = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    mix_l[:fi] *= fade_in
    mix_r[:fi] *= fade_in
    mix_l[-fo:] *= fade_out
    mix_r[-fo:] *= fade_out

    # Soft limiter & normalize to -1 dBFS (~0.891)
    mix_l = np.tanh(mix_l * 1.25)
    mix_r = np.tanh(mix_r * 1.25)
    peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-6)
    gain = 0.891 / peak
    mix_l *= gain
    mix_r *= gain

    # Interleave to 16-bit PCM stereo WAV
    interleaved = np.empty(TOTAL_SAMPLES * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(mix_l * 32767.0, -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(mix_r * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(interleaved.tobytes())

    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({DURATION/60:.1f} min, {size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
