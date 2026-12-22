#!/usr/bin/env python3
"""
Apply clean, ear-pleasing spatial surround-sound enhancement ONLY
(does NOT alter pitch, tempo, vocals, melody, or arrangement).

Processing:
  1. Decode input audio via imageio-ffmpeg to 44.1 kHz float32 stereo
  2. Split low (<150 Hz) and mid/high (>=150 Hz) so kick/bass stays tight & centered
  3. Gentle Mid/Side widening on mid/high frequencies (1.38x side boost)
  4. Very subtle warm cross-channel early reflections for room/surround feel
  5. Transparent peak limiting & normalize to -0.8 dBFS
  6. Encode directly to 192 kbps MP3
"""

import glob
import os
import subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg
import lameenc

SR = 44100


def main() -> None:
    matches = glob.glob("downloads/*K4DyBUG242c*.opus")
    if not matches:
        raise FileNotFoundError("Could not find uploaded On & On .opus file in downloads/")
    src_path = matches[0]
    out_path = os.path.join("downloads", "Cartoon_Jeja_On_and_On_Spatial_Surround.mp3")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg, "-v", "error", "-i", src_path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "pipe:1",
    ]
    print(f"Decoding {src_path}...")
    raw = subprocess.check_output(cmd)
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    L = audio[:, 0].copy()
    R = audio[:, 1].copy()

    # 1. Split low (<150 Hz) vs mid/high (>=150 Hz) so bass punch stays centered
    sos_lp = signal.butter(3, 150.0 / (SR / 2), btype="lowpass", output="sos")
    sos_hp = signal.butter(3, 150.0 / (SR / 2), btype="highpass", output="sos")
    L_lo = signal.sosfiltfilt(sos_lp, L).astype(np.float32)
    R_lo = signal.sosfiltfilt(sos_lp, R).astype(np.float32)
    L_hi = signal.sosfiltfilt(sos_hp, L).astype(np.float32)
    R_hi = signal.sosfiltfilt(sos_hp, R).astype(np.float32)

    # Keep bass tight & mono-centered
    bass_mono = 0.5 * (L_lo + R_lo)

    # 2. Gentle Mid/Side widening on mid/highs (pure surround openness, zero tonal change)
    mid = 0.5 * (L_hi + R_hi)
    side = 0.5 * (L_hi - R_hi) * 1.38
    L_w = mid + side
    R_w = mid - side

    # 3. Very subtle cross-channel early reflections for Dolby-style room feel
    ref_l = np.zeros_like(L_w)
    ref_r = np.zeros_like(R_w)
    for d_ms, g in [(17.0, 0.09), (31.0, 0.06), (49.0, 0.04)]:
        d = int(SR * d_ms / 1000.0)
        ref_l[d:] += R_w[:-d] * g
        ref_r[d:] += L_w[:-d] * g
    # Warm low-pass on reflections only so vocals stay crisp
    sos_ref = signal.butter(2, 3600.0 / (SR / 2), btype="lowpass", output="sos")
    ref_l = signal.sosfilt(sos_ref, ref_l).astype(np.float32)
    ref_r = signal.sosfilt(sos_ref, ref_r).astype(np.float32)

    out_L = bass_mono + L_w + ref_l
    out_R = bass_mono + R_w + ref_r

    # 4. Transparent soft limiter & normalize to -0.8 dBFS (~0.912)
    peak = max(float(np.max(np.abs(out_L))), float(np.max(np.abs(out_R))), 1e-6)
    out_L *= 0.912 / peak
    out_R *= 0.912 / peak

    # 5. Encode directly to 192 kbps MP3
    pcm = np.empty(len(out_L) * 2, dtype=np.int16)
    pcm[0::2] = np.clip(out_L * 32767.0, -32767, 32767).astype(np.int16)
    pcm[1::2] = np.clip(out_R * 32767.0, -32767, 32767).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(192)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(2)
    with open(out_path, "wb") as f:
        f.write(enc.encode(pcm.tobytes()) + enc.flush())

    dur_s = len(out_L) / SR
    mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done! Saved {out_path} ({dur_s/60:.2f} min, {mb:.2f} MB, 192 kbps MP3)")


if __name__ == "__main__":
    main()
