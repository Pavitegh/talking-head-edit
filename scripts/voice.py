#!/usr/bin/env python3
"""Make the voice track for the composition: optional noise removal, then loudness to target.

  $PY voice.py <trimmed.mp4> <comp/voice.wav> [--denoise [--strength 18]] [--lufs -14] [--tp -1.5]

- --denoise runs DeepFilterNet (setup.sh --with-denoise) with delay compensation, so the voice
  stays in sync with the lips, and an attenuation limit (--strength dB, default 18) so it
  removes room noise and hum without the "underwater" sound of full suppression. Claude cannot
  hear the result: ask the user to listen and say if it sounds processed (then lower --strength
  or drop --denoise).
- Loudness: measure, apply the exact gain, limit peaks, re-measure and correct (up to 3 times). Lands
  within 0.3 LU of the target. (One-pass loudnorm undershoots on short clips, and two-pass
  linear loudnorm backs off whenever peaks would clip.)
Output: 48 kHz stereo WAV (the voice on both channels), same length as the input. Stereo
matters: HyperFrames renders stereo, and a mono file measured at -14 plays back 3 dB louder
(-11 LUFS) once it is copied to both channels. Mute every video element in the
composition and play this one <audio> so the voice is not doubled.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BIN, COOL, duration  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("out")
ap.add_argument("--denoise", action="store_true")
ap.add_argument("--strength", type=float, default=18, help="max noise reduction in dB")
ap.add_argument("--lufs", type=float, default=-14)
ap.add_argument("--tp", type=float, default=-1.5)
args = ap.parse_args()

dur = duration(args.video)
tmp = Path(tempfile.mkdtemp())
src = tmp / "voice.wav"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", args.video, "-map", "0:a:0", "-ac", "1",
                "-ar", "48000", "-c:a", "pcm_s16le", str(src)], check=True)

if args.denoise:
    df = BIN / "deep-filter"
    if not df.exists():
        sys.exit("deep-filter is not installed: run setup.sh --with-denoise (or drop --denoise)")
    (tmp / "df").mkdir()
    subprocess.run(COOL + [str(df), "-D", "-a", str(args.strength), "-o", str(tmp / "df"), str(src)],
                   check=True, capture_output=True)
    src = tmp / "df" / "voice.wav"            # -D trims the model delay: pad back to full length
    print(f"denoised (DeepFilterNet, limit {args.strength:g} dB)")


def measure(path):
    log = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    return float(i[-1]), float(tp[-1])


# Gain to the target, then a limiter 0.5 dB under the true-peak ceiling (alimiter works on
# samples, so leave room for inter-sample peaks); one correction pass for what the limiter took.
before, _ = measure(src)
limit = 10 ** ((args.tp - 0.5) / 20)
gain = args.lufs - (before + 3.01)          # mono -> identical L/R adds 3 dB of loudness
Path(args.out).parent.mkdir(parents=True, exist_ok=True)
for _ in range(4):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af",
                    f"volume={gain:.2f}dB,alimiter=limit={limit:.4f}:attack=5:release=50:level=false,"
                    f"apad=whole_dur={dur:.4f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", args.out],
                   check=True)
    lufs, peak = measure(args.out)
    if abs(lufs - args.lufs) <= 0.3:
        break
    gain += args.lufs - lufs
shutil.rmtree(tmp)
print(f"{before:.1f} LUFS (mono) -> {lufs:.1f} LUFS stereo, true peak {peak:.1f} dBFS (target {args.lufs:g} / {args.tp:g})")
print(f"-> {args.out}")
