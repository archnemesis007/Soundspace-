#!/usr/bin/env python3
"""
Apply UNIQUE, song-specific per-layer 3D spatial choreography to selected
tracks in downloads/ — every song gets its own distinct crossover, motion
curve, speed, stereo width, and reflection profile (zero repeated templates).

Outputs go to downloads/3d/ as 192 kbps MP3.
"""

import os
import subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg
import lameenc

SR = 44100


def pan_stereo(mono: np.ndarray, pan: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ang = (np.clip(pan, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
    return mono * np.cos(ang), mono * np.sin(ang)


def decode_audio(path: str) -> tuple[np.ndarray, np.ndarray]:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg, "-v", "error", "-i", path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    return audio[:, 0].copy(), audio[:, 1].copy()


def encode_mp3(L: np.ndarray, R: np.ndarray, out_path: str) -> None:
    peak = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    L *= 0.912 / peak
    R *= 0.912 / peak
    pcm = np.empty(len(L) * 2, dtype=np.int16)
    pcm[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)
    enc = lameenc.Encoder()
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    with open(out_path, "wb") as f:
        f.write(enc.encode(pcm.tobytes()) + enc.flush())
    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Saved {out_path} ({len(L)/SR/60:.2f} min, {mb:.2f} MB)")


def choreograph_track(src: str, out: str, cfg: dict) -> None:
    L, R = decode_audio(src)
    n = len(L)
    t = np.arange(n, dtype=np.float32) / SR

    lo_hz, hi_hz = cfg["lo_hz"], cfg["hi_hz"]
    sos_lo = signal.butter(4, lo_hz / (SR / 2), btype="lowpass", output="sos")
    sos_mhp = signal.butter(4, lo_hz / (SR / 2), btype="highpass", output="sos")
    sos_mlp = signal.butter(4, hi_hz / (SR / 2), btype="lowpass", output="sos")
    sos_hi = signal.butter(4, hi_hz / (SR / 2), btype="highpass", output="sos")

    # 1. Bass anchor
    bass = 0.5 * (signal.sosfiltfilt(sos_lo, L) + signal.sosfiltfilt(sos_lo, R)).astype(np.float32)
    bass_L, bass_R = pan_stereo(bass, np.full(n, cfg["bass_pan"], dtype=np.float32))

    # 2. Mid core (melody/center)
    L_mid = signal.sosfiltfilt(sos_mlp, signal.sosfiltfilt(sos_mhp, L)).astype(np.float32)
    R_mid = signal.sosfiltfilt(sos_mlp, signal.sosfiltfilt(sos_mhp, R)).astype(np.float32)
    mid_c = 0.5 * (L_mid + R_mid)
    side_c = 0.5 * (L_mid - R_mid)

    mid_pan = cfg["mid_amp"] * np.sin(2.0 * np.pi * t / cfg["mid_period"] + cfg["mid_phase"])
    mid_L, mid_R = pan_stereo(mid_c, mid_pan)

    # 3. Side chords / atmosphere
    side_gain = cfg["side_base"] + cfg["side_mod"] * np.cos(2.0 * np.pi * t / cfg["side_period"])
    sL = side_c * side_gain
    sR = -side_c * side_gain
    side_shift = cfg["side_shift"] * np.sin(2.0 * np.pi * t / cfg["side_period"])
    syn_L = sL * (1.0 + 0.15 * side_shift)
    syn_R = sR * (1.0 - 0.15 * side_shift)

    # 4. High air / sparkle / percussion
    L_hi = signal.sosfiltfilt(sos_hi, L).astype(np.float32)
    R_hi = signal.sosfiltfilt(sos_hi, R).astype(np.float32)
    air_m = 0.5 * (L_hi + R_hi)
    air_s = 0.5 * (L_hi - R_hi) * cfg["air_width"]
    air_pan = cfg["air_amp"] * np.sin(2.0 * np.pi * t / cfg["air_period"] + cfg["air_phase"])
    air_L, air_R = pan_stereo(air_m, air_pan)
    air_L += air_s
    air_R -= air_s

    # 5. Song-specific spatial reflections
    ref_L = np.zeros(n, dtype=np.float32)
    ref_R = np.zeros(n, dtype=np.float32)
    for d_ms, g in cfg["reflections"]:
        d = int(SR * d_ms / 1000.0)
        ref_L[d:] += (syn_R[:-d] * 0.65 + air_R[:-d] * 0.35) * g
        ref_R[d:] += (syn_L[:-d] * 0.65 + air_L[:-d] * 0.35) * g

    encode_mp3(bass_L + mid_L + syn_L + air_L + ref_L, bass_R + mid_R + syn_R + air_R + ref_R, out)


def main() -> None:
    os.makedirs("downloads/3d", exist_ok=True)
    profiles = [
        (
            "downloads/03_interstellar_cosmos.mp3",
            "downloads/3d/03_interstellar_cosmos_3d.mp3",
            {
                "lo_hz": 140.0, "hi_hz": 3800.0,
                "bass_pan": 0.0,
                "mid_amp": 0.18, "mid_period": 26.0, "mid_phase": 0.0,
                "side_base": 1.45, "side_mod": 0.32, "side_period": 22.0, "side_shift": 0.9,
                "air_amp": 0.88, "air_period": 11.0, "air_phase": np.pi / 2, "air_width": 1.5,
                "reflections": [(32.0, 0.13), (57.0, 0.09)],
            },
        ),
        (
            "downloads/07_afrobeat_flute_loop.mp3",
            "downloads/3d/07_afrobeat_flute_loop_3d.mp3",
            {
                "lo_hz": 180.0, "hi_hz": 4200.0,
                "bass_pan": 0.0,
                "mid_amp": 0.30, "mid_period": 5.2, "mid_phase": 0.0,
                "side_base": 1.30, "side_mod": 0.25, "side_period": 10.4, "side_shift": 0.65,
                "air_amp": 0.92, "air_period": 3.8, "air_phase": np.pi, "air_width": 1.35,
                "reflections": [(14.0, 0.08), (27.0, 0.05)],
            },
        ),
        (
            "downloads/11_paris_slow_dance.mp3",
            "downloads/3d/11_paris_slow_dance_3d.mp3",
            {
                "lo_hz": 155.0, "hi_hz": 4800.0,
                "bass_pan": -0.08,
                "mid_amp": 0.24, "mid_period": 5.3, "mid_phase": 0.4,
                "side_base": 1.38, "side_mod": 0.26, "side_period": 16.0, "side_shift": 0.8,
                "air_amp": 0.82, "air_period": 9.0, "air_phase": -np.pi / 3, "air_width": 1.45,
                "reflections": [(23.0, 0.10), (41.0, 0.06)],
            },
        ),
    ]
    for src, out, cfg in profiles:
        print(f"Choreographing {src} -> {out}...")
        choreograph_track(src, out, cfg)


if __name__ == "__main__":
    main()
