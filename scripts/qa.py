#!/usr/bin/env python3
"""Checks on a rendered draft before it goes to the user.

  $PY qa.py <draft.mp4> --out edit/qa [--every 1.5]

Prints and saves qa.txt with: size/fps/length, audio and video lengths matching, loudness
(LUFS) and true peak, black or letterbox edges (cropdetect), black frames, whether frame 1
is black, long silences. Saves first.jpg and sheet.jpg. Claude must then LOOK at sheet.jpg and
first.jpg for: face covered, unreadable captions, wrong colours, misspelt words.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import COOL  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--out", required=True)
ap.add_argument("--every", type=float, default=1.5)
args = ap.parse_args()
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
v = args.video


def ff(*filters, audio=False):
    sel = ["-af" if audio else "-vf", ",".join(filters)]
    return subprocess.run(COOL + ["ffmpeg", "-v", "info", "-i", v, *sel,
                           *([] if audio else ["-an"]), "-f", "null", "-"],
                          capture_output=True, text=True).stderr


report = []
info = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
    "stream=codec_type,width,height,r_frame_rate,duration,color_transfer:format=duration",
    "-of", "default=nw=1", v], text=True)
report.append("== file\n" + info.strip())
lens = [float(x) for x in re.findall(r"^duration=([\d.]+)", info, re.M)]
if len(lens) >= 3 and abs(lens[0] - lens[1]) > 0.1:
    report.append(f"== audio/video lengths differ by {abs(lens[0] - lens[1]):.2f}s: check the voice track")
if re.search(r"color_transfer=(arib-std-b67|smpte2084)", info):
    report.append("== HDR output: the cut-out alpha was probably lost, see SKILL.md step 2.0")

crops = re.findall(r"crop=(\d+:\d+:\d+:\d+)", ff("cropdetect=limit=24:round=2:reset=0"))
w = re.search(r"width=(\d+)", info)[1]
h = re.search(r"height=(\d+)", info)[1]
final_crop = crops[-1] if crops else None
edges = "none" if not final_crop or final_crop.startswith(f"{w}:{h}") else f"crop would be {final_crop}"
report.append(f"== black edges: {edges}")

blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", ff("blackdetect=d=0.05:pix_th=0.08"))
report.append("== black frames: " + (", ".join(f"{a}-{b}s" for a, b in blacks) or "none"))
first_black = any(float(a) == 0 for a, _ in blacks)
report.append(f"== first frame black: {'YES - fix it' if first_black else 'no'}")

if "codec_type=audio" in info:
    log = ff("ebur128=peak=true", audio=True)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    report.append(f"== loudness: {lufs[-1] if lufs else '?'} LUFS (social target about -14), "
                  f"true peak {peak[-1] if peak else '?'} dBFS (keep under -1)")
    sil = re.findall(r"silence_start: ([\d.]+)", ff("silencedetect=n=-45dB:d=0.8", audio=True))
    report.append("== silences > 0.8s at: " + (", ".join(sil) or "none"))
else:
    report.append("== audio: MISSING")

subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", v, "-frames:v", "1", "-q:v", "2",
                str(out / "first.jpg")], check=True)
subprocess.run([sys.executable, str(HERE / "frames.py"), "sheet", v, str(out / "sheet.jpg"),
                "--every", str(args.every)], check=True, capture_output=True)
text = "\n".join(report)
(out / "qa.txt").write_text(text + "\n")
print(text)
print(f"-> look at {out}/first.jpg and {out}/sheet.jpg")
