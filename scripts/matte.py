#!/usr/bin/env python3
"""Turn the trimmed clip into the layers the edit needs.

  python3 matte.py <trimmed.mp4> --out layers/ [--quality balanced] [--blur 18]

Writes into --out:
  matte.mp4      white = person (from the Mac's Vision person segmentation)
  cutout.webm    the person only, transparent background (VP9 + alpha; Chrome and
                 HyperFrames play it). Put graphics BETWEEN background.mp4 and this.
  Input must be SDR: run to_sdr.py first on iPhone/HDR footage (this script refuses HDR).
  background.mp4 the whole frame blurred, with audio. With the sharp cutout.webm laid on
                 top it reads as portrait mode. --blur 0 = no blur (plain copy).

The matte is smoothed over 3 frames and its edge softened so hair does not flicker.
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COOL = ["nice", "-n", "15", "taskpolicy", "-b"]

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--out", required=True)
ap.add_argument("--quality", default="balanced", choices=["fast", "balanced", "accurate"])
ap.add_argument("--blur", type=float, default=18)
args = ap.parse_args()

trc = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "stream=color_transfer", "-of", "default=nw=1:nk=1", args.video], text=True).strip()
if trc in ("arib-std-b67", "smpte2084"):
    sys.exit(f"{args.video} is HDR ({trc}). HDR layers make HyperFrames drop the cut-out's alpha.\n"
             "Run to_sdr.py on the raw file, cut from that copy, then matte the new trim.")

out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
binary = HERE / "bin" / "person_matte"
if not binary.exists():
    subprocess.run(["bash", str(HERE / "setup.sh")], check=True)

matte = out / "matte.mp4"
# reuse an existing matte only if it was made from this exact input (a re-trim needs a new one)
if not matte.exists() or matte.stat().st_mtime < Path(args.video).stat().st_mtime:
    subprocess.run(COOL + [str(binary), args.video, str(matte), args.quality], check=True)

soft = "format=gray,tmix=frames=3,gblur=sigma=2"
ff = COOL + ["ffmpeg", "-y", "-v", "error", "-stats", "-threads", "4", "-i", args.video, "-i", str(matte)]
subprocess.run(ff + ["-filter_complex", f"[1:v]{soft}[m];[0:v][m]alphamerge,format=yuva420p[o]",
                     "-map", "[o]", "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "24",
                     "-row-mt", "1", "-deadline", "good", "-cpu-used", "4",
                     "-auto-alt-ref", "0", "-colorspace", "bt709", "-color_primaries", "bt709",
                     "-color_trc", "bt709", str(out / "cutout.webm")], check=True)
bg = f"[0:v]gblur=sigma={args.blur}[o]" if args.blur > 0 else "[0:v]null[o]"
subprocess.run(ff + ["-filter_complex", bg, "-map", "[o]", "-map", "0:a?", "-c:v", "libx264",
                     "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out / "background.mp4")],
               check=True)
print(f"-> {out}/matte.mp4, cutout.webm, background.mp4")
