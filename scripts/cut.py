#!/usr/bin/env python3
"""Cut a raw recording down to the kept takes, always from the ORIGINAL file.

  python3 cut.py <raw video> <keep.json> --words words.json --plan     # print the cut list
  python3 cut.py <raw video> <keep.json> --preview out_preview.mp4     # small, fast
  python3 cut.py <raw video> <keep.json> --final   trimmed.mp4         # full quality

keep.json (written by Claude after reading transcript.txt):
  {"keep": [{"from": 3.10, "to": 7.92, "note": "intro, take 3"}, ...],
   "unsure": ["10.4-12.0: 'so basically' might be a filler"]}

Times are word boundaries from words.json. Each kept span gets a little padding
(--pad-in / --pad-out) and a 15 ms audio fade at both edges so joins do not click.
Output has no rotation metadata, which person_matte needs.
"""
import argparse
import json
import subprocess
import sys

COOL = ["nice", "-n", "15", "taskpolicy", "-b"]

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("keep")
ap.add_argument("--words")
ap.add_argument("--plan", action="store_true")
ap.add_argument("--preview")
ap.add_argument("--final")
ap.add_argument("--audio", help="replacement audio already synced to the video (sync_audio.py)")
ap.add_argument("--pad-in", type=float, default=0.06)
ap.add_argument("--pad-out", type=float, default=0.15)
args = ap.parse_args()

spans = json.load(open(args.keep))["keep"]
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                     "-of", "csv=p=0", args.video]).strip())
segs = []
for sp in spans:
    a, b = max(0.0, sp["from"] - args.pad_in), min(dur, sp["to"] + args.pad_out)
    if segs and a < segs[-1][1]:          # padding made two spans overlap: merge them
        segs[-1][1] = b
    else:
        segs.append([a, b])

if args.plan:
    words = json.load(open(args.words))["words"] if args.words else []
    def text(a, b):
        return " ".join(w["w"] for w in words if w["s"] >= a - 0.01 and w["e"] <= b + 0.01)
    t, kept = 0.0, 0.0
    for a, b in segs:
        if a - t > 0.05:
            print(f"CUT  {t:7.2f}-{a:7.2f}  {text(t, a)[:90]}")
        print(f"KEEP {a:7.2f}-{b:7.2f}  {text(a, b)[:90]}")
        kept += b - a
        t = b
    if dur - t > 0.05:
        print(f"CUT  {t:7.2f}-{dur:7.2f}  {text(t, dur)[:90]}")
    for u in json.load(open(args.keep)).get("unsure", []):
        print(f"???  {u}")
    print(f"\n{dur:.1f}s -> {kept:.1f}s ({len(segs)} pieces)")
    sys.exit()

target, preview = (args.preview, True) if args.preview else (args.final, False)
if args.final:
    trc = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=color_transfer", "-of", "default=nw=1:nk=1", args.video], text=True).strip()
    if trc in ("arib-std-b67", "smpte2084"):
        sys.exit(f"{args.video} is HDR ({trc}): run to_sdr.py first and cut --final from the SDR copy.")
if not target:
    sys.exit("give --plan, --preview or --final")

aud_in = "1:a" if args.audio else "0:a"
f = []
for i, (a, b) in enumerate(segs):
    d = b - a
    f.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}]")
    f.append(f"[{aud_in}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
             f"afade=t=in:d=0.015,afade=t=out:st={max(0, d - 0.015):.3f}:d=0.015[a{i}]")
f.append("".join(f"[v{i}][a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=1[v][a]")
vout = "[v]"
if preview:
    f.append("[v]scale=-2:480[vs]")
    vout = "[vs]"

cmd = COOL + ["ffmpeg", "-y", "-v", "error", "-stats", "-i", args.video]
if args.audio:
    cmd += ["-i", args.audio]
cmd += ["-filter_complex", ";".join(f), "-map", vout, "-map", "[a]", "-threads", "4",
        "-metadata:s:v", "rotate=0"]
if preview:
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k"]
else:
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k"]
cmd += ["-movflags", "+faststart", target]
subprocess.run(cmd, check=True)
print(f"-> {target}")
