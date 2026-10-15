#!/usr/bin/env python3
"""Measure reference videos so the style rules rest on evidence, not guesses.

  python3 refs.py <folder of reference videos> --out edit/refs [--transcribe]

Per video, into --out/<name>/:
  hook.jpg    first 6 s, a frame every 0.5 s (how the video opens), 6 per row
  sheet.jpg   whole video, a frame every 2 s, 6 per row (captions, zooms, graphics, colours)
  stats.json  size, fps, length, cut times, average shot length, words per minute
And --out/summary.md: one table row per video. Look at the jpgs yourself to read
caption position, fonts, colours, zoom habits and graphics.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
COOL = ["nice", "-n", "15", "taskpolicy", "-b"]
WHISPER_PY = Path.home() / ".instagram-analysis-env/bin/python"
EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--out", required=True)
ap.add_argument("--transcribe", action="store_true")
ap.add_argument("--threshold", type=float, default=10, help="scdet score that counts as a cut")
args = ap.parse_args()


def probe(v):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(v)]))
    s = j["streams"][0]
    num, den = map(int, s["r_frame_rate"].split("/"))
    return s["width"], s["height"], round(num / den, 2), float(j["format"]["duration"])


def cuts(v):
    log = subprocess.run(COOL + ["ffmpeg", "-v", "info", "-i", str(v), "-vf",
                                 f"scale=320:-2,scdet=threshold={args.threshold}", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return [round(float(t), 2) for t in re.findall(r"lavfi\.scd\.time:\s*([\d.]+)", log)]


def sheet(v, out, every, start=0, length=None, height=240):
    dur = ["-t", str(length)] if length else []
    n = int((length or probe(v)[3]) / every) + 1
    cols = 6
    rows = -(-n // cols)
    vf = f"fps=1/{every},scale=-2:{height},tile={cols}x{rows}:padding=3"
    subprocess.run(COOL + ["ffmpeg", "-y", "-v", "error", "-ss", str(start), *dur, "-i", str(v),
                           "-vf", vf, "-frames:v", "1", "-q:v", "4", str(out)], check=True)


out = Path(args.out)
rows = ["| video | size | fps | length | cuts | avg shot | words/min |", "|---|---|---|---|---|---|---|"]
for v in sorted(p for p in Path(args.folder).rglob("*") if p.suffix.lower() in EXT):
    d = out / v.stem
    d.mkdir(parents=True, exist_ok=True)
    w, h, fps, dur = probe(v)
    c = cuts(v)
    sheet(v, d / "hook.jpg", 0.5, length=min(6, dur))
    sheet(v, d / "sheet.jpg", 2.0)
    wpm = None
    if args.transcribe and WHISPER_PY.exists():
        subprocess.run([str(WHISPER_PY), str(HERE / "transcribe.py"), str(v), "--out", str(d)],
                       capture_output=True)
        wj = d / "words.json"
        if wj.exists():
            wpm = round(len(json.loads(wj.read_text())["words"]) / (dur / 60))
    stats = {"file": str(v), "size": f"{w}x{h}", "fps": fps, "seconds": round(dur, 1),
             "cuts": c, "avg_shot_s": round(dur / (len(c) + 1), 2), "words_per_min": wpm}
    (d / "stats.json").write_text(json.dumps(stats, indent=1))
    rows.append(f"| {v.name} | {w}x{h} | {fps} | {dur:.1f}s | {len(c)} | {stats['avg_shot_s']}s | {wpm or '-'} |")
    print(f"  {v.name}: {len(c)} cuts, {dur:.0f}s", flush=True)

(out / "summary.md").write_text("\n".join(rows) + "\n")
print(f"-> {out}/summary.md")
