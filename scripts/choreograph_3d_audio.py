#!/usr/bin/env python3
"""
Per-instrument / per-layer 3D spatial choreography for the uploaded
Cartoon, Jeja - On & On (.opus) track — NOT a generic "8D" spin of the
whole song together.

Uses multiband + Mid/Side decomposition so each musical role moves
independently in 3D space:
  1. Sub / Kick (<160 Hz)             -> Locked dead-center for solid punch
  2. Vocals / Center Core (Mid band)  -> Grounded front-center (±0.12 breathe)
  3. Synths / Chords (Side band)      -> Wide figure-8 sweep (14s cycle, ±0.85)
  4. Hi-Hats / Air / Shimmer (>4.5k)  -> Faster opposing orbit (7.5s, ±0.92)
                                         with subtle elevation-like early air

Exports directly to 192 kbps MP3:
  downloads/Cartoon_Jeja_On_and_On_3D_Choreographed.mp3
"""

import glob
import os
import subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg
import lameenc

SR = 44100


def pan_stereo(mono: np.ndarray, pan_curve: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Equal-power panning along a time-varying curve in [-1, 1]."""
    ang = (np.clip(pan_curve, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
    return mono * np.cos(ang), mono * np.sin(ang)


def main() -> None:
    matches = glob.glob("downloads/*K4DyBUG242c*.opus")
    if not matches:
        raise FileNotFoundError("Could not find uploaded On & On .opus file in downloads/")
    src_path = matches[0]
    out_path = os.path.join("downloads", "Cartoon_Jeja_On_and_On_3D_Choreographed.mp3")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg, "-v", "error", "-i", src_path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "pipe:1",
    ]
    print(f"Decoding {src_path}...")
    raw = subprocess.check_output(cmd)
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    L, R = audio[:, 0].copy(), audio[:, 1].copy()
    n = len(L)
    t = np.arange(n, dtype=np.float32) / SR

    # 4-layer decomposition via zero-phase Butterworth crossovers
    sos_lo = signal.butter(4, 160.0 / (SR / 2), btype="lowpass", output="sos")
    sos_mid_hp = signal.butter(4, 160.0 / (SR / 2), btype="highpass", output="sos")
    sos_mid_lp = signal.butter(4, 4500.0 / (SR / 2), btype="lowpass", output="sos")
    sos_hi = signal.butter(4, 4500.0 / (SR / 2), btype="highpass", output="sos")

    # Layer 1: Sub / Kick (<160 Hz) -> LOCKED DEAD CENTER
    L_lo = signal.sosfiltfilt(sos_lo, L).astype(np.float32)
    R_lo = signal.sosfiltfilt(sos_lo, R).astype(np.float32)
    bass_mono = 0.5 * (L_lo + R_lo)

    # Mid band (160 Hz - 4.5 kHz) split into Mid (vocals/core) & Side (synths/chords)
    L_mid = signal.sosfiltfilt(sos_mid_lp, signal.sosfiltfilt(sos_mid_hp, L)).astype(np.float32)
    R_mid = signal.sosfiltfilt(sos_mid_lp, signal.sosfiltfilt(sos_mid_hp, R)).astype(np.float32)
    vox_mid = 0.5 * (L_mid + R_mid)
    synth_side = 0.5 * (L_mid - R_mid)

    # Layer 2: Lead Vocals / Center Core -> Front-center subtle breathing sway (±0.12)
    vox_pan = 0.12 * np.sin(2.0 * np.pi * t / 18.0)
    vox_L, vox_R = pan_stereo(vox_mid, vox_pan)

    # Layer 3: Synths / Chords (Side energy) -> Wide counter-rotating figure-8 sweep
    synth_pan_l = np.clip(-0.72 + 0.35 * np.sin(2.0 * np.pi * t / 14.0), -0.95, 0.95)
    synth_pan_r = np.clip(0.72 - 0.35 * np.sin(2.0 * np.pi * t / 14.0), -0.95, 0.95)
    # Keep stereo polarity with smooth width modulation
    sw_gain = 1.32 + 0.28 * np.cos(2.0 * np.pi * t / 14.0)
    sL_pos, sL_bleed = pan_stereo(synth_side * sw_gain, synth_pan_l)
    sR_bleed, sR_pos = pan_stereo(-synth_side * sw_gain, synth_pan_r)
    syn_L = sL_pos + sR_bleed * 0.35
    syn_R = sR_pos + sL_bleed * 0.35

    # Layer 4: Hi-Hats / Percussion / Air (>4.5 kHz) -> Independent brisk opposing orbit
    L_hi = signal.sosfiltfilt(sos_hi, L).astype(np.float32)
    R_hi = signal.sosfiltfilt(sos_hi, R).astype(np.float32)
    air_mid = 0.5 * (L_hi + R_hi)
    air_side = 0.5 * (L_hi - R_hi) * 1.40
    # Brisk 7.5s orbit moving OPPOSITE to the synth sweep
    air_pan = -0.78 * np.sin(2.0 * np.pi * t / 7.5)
    air_L, air_R = pan_stereo(air_mid, air_pan)
    air_L += air_side
    air_R -= air_side

    # Gentle elevation-style early reflections on synths & air ONLY (vocals stay crisp)
    ref_L = np.zeros(n, dtype=np.float32)
    ref_R = np.zeros(n, dtype=np.float32)
    for d_ms, g in [(19.0, 0.11), (37.0, 0.07)]:
        d = int(SR * d_ms / 1000.0)
        ref_L[d:] += (syn_R[:-d] * 0.7 + air_R[:-d] * 0.3) * g
        ref_R[d:] += (syn_L[:-d] * 0.7 + air_L[:-d] * 0.3) * g

    # Recombine all 4 independently choreographed layers
    out_L = bass_mono + vox_L + syn_L + air_L + ref_L
    out_R = bass_mono + vox_R + syn_R + air_R + ref_R

    # Transparent peak normalize to -0.8 dBFS (~0.912)
    peak = max(float(np.max(np.abs(out_L))), float(np.max(np.abs(out_R))), 1e-6)
    out_L *= 0.912 / peak
    out_R *= 0.912 / peak

    pcm = np.empty(n * 2, dtype=np.int16)
    pcm[0::2] = np.clip(out_L * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(out_R * 32767.0, -32767, 32767).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    with open(out_path, "wb") as f:
        f.write(enc.encode(pcm.tobytes()) + enc.flush())

    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({n/SR/60:.2f} min, {mb:.2f} MB, 192 kbps MP3)")


if __name__ == "__main__":
    main()
