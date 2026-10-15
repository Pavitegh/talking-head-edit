#!/usr/bin/env python3
"""Stills and contact sheets, for looking at a video without watching it.

  $PY frames.py sheet  <video> <out.jpg> [--every 1.0] [--cols 6]   # grid of frames
  $PY frames.py at     <video> <out_dir> 3.2 7.85 12.0 ...          # one still per time
  $PY frames.py lines  <video> <transcript.txt> <out_dir>           # one still per line
                                                                        # (storyboard stills)
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import COOL  # noqa: E402


def still(video, t, path, height=720):
    subprocess.run(COOL + ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
                           "-frames:v", "1", "-vf", f"scale=-2:{height}", "-q:v", "3", str(path)],
                   check=True)


def main():
    mode, video = sys.argv[1], sys.argv[2]
    if mode == "sheet":
        out = sys.argv[3]
        every = float(sys.argv[sys.argv.index("--every") + 1]) if "--every" in sys.argv else 1.0
        cols = int(sys.argv[sys.argv.index("--cols") + 1]) if "--cols" in sys.argv else 6
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                             "format=duration", "-of", "csv=p=0", video]))
        rows = max(1, -(-int(dur / every) // cols))
        vf = f"fps=1/{every},scale=-2:300,tile={cols}x{rows}:padding=4"  # times printed, not burned in
        subprocess.run(COOL + ["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", vf,
                               "-frames:v", "1", "-q:v", "3", out], check=True)
        print(f"-> {out} ({rows}x{cols}, read left to right; tile k (from 0) is at about "
              f"k*{every:g} s)")
    elif mode == "at":
        out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
        for t in map(float, sys.argv[4:]):
            still(video, t, out / f"t{t:07.2f}.jpg")
        print(f"-> {out}")
    elif mode == "lines":
        out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
        n = 0
        for line in open(sys.argv[3]):
            m = re.match(r"\[([\d.]+)-([\d.]+)\]\s*(.*)", line)
            if m:
                n += 1
                a, b = float(m[1]), float(m[2])
                still(video, (a + b) / 2, out / f"{n:02d}.jpg")
        print(f"-> {n} stills in {out}")
    else:
        sys.exit(__doc__)


main()
