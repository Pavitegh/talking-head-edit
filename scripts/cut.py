#!/usr/bin/env python3
"""Cut a raw recording down to the kept takes, always from the ORIGINAL (or its SDR copy).

  $PY cut.py <raw video> <keep.json> --plan              # print the cut list, nothing rendered
  $PY cut.py <raw video> <keep.json> --preview out.mp4   # 480p, fast, for checking
  $PY cut.py <raw video> <keep.json> --final trimmed.mp4 # full quality, constant frame rate

keep.json (written by Claude after reading transcript.txt):
  {"keep": [{"from": 3.10, "to": 7.92, "note": "intro, take 3"}, ...],
   "unsure": ["10.4-12.0: 'so basically' might be a filler"]}

`from`/`to` are word edges from words.json (found next to keep.json, or --words). Each edge is
snapped to the audio: if the speech carries on past it (a word Whisper ended early, a trailing
"s"), the cut moves outward until the sound stops, but never into a neighbouring word that is
not kept. Then --pad-in / --pad-out of room tone is added and a 15 ms fade at every join, so
words are not clipped and joins do not click. --no-snap uses the plain times.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import COOL, duration, envelope, is_hdr, speech_threshold, video_info  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("keep")
ap.add_argument("--words", help="words.json (default: next to keep.json)")
ap.add_argument("--plan", action="store_true")
ap.add_argument("--preview")
ap.add_argument("--final")
ap.add_argument("--audio", help="replacement audio already synced to the video (sync_audio.py)")
ap.add_argument("--pad-in", type=float, default=0.06)
ap.add_argument("--pad-out", type=float, default=0.10)
ap.add_argument("--no-snap", action="store_true")
args = ap.parse_args()

keep = json.load(open(args.keep))
spans = sorted((sp["from"], sp["to"]) for sp in keep["keep"])
dur = duration(args.video)
words_path = Path(args.words) if args.words else Path(args.keep).with_name("words.json")
words = json.load(open(words_path))["words"] if words_path.exists() else []

HOP = 0.01
segs = []
if words and not args.no_snap:
    db = envelope(args.video, HOP, audio=args.audio)
    thr = speech_threshold(db)[0]
    loud = db >= thr
    last = len(db) - 1

    def kept(w):
        return any(a - 0.02 <= w["s"] and w["e"] <= b + 0.02 for a, b in spans)

    for a, b in spans:
        prev = [w["e"] for w in words if w["e"] <= a + 0.001 and not kept(w)]
        nxt = [w["s"] for w in words if w["s"] >= b - 0.001 and not kept(w)]
        lo = max(prev) + 0.02 if prev else 0.0          # never reach back into a cut word
        hi = min(nxt) - 0.02 if nxt else dur            # never reach forward into a cut word
        j = int(a / HOP)
        while j > 0 and loud[j - 1] and (j - 1) * HOP > max(lo, a - 0.3):
            j -= 1
        start = max(lo, j * HOP - args.pad_in)
        k = min(last, int(b / HOP))
        while k < last and loud[k] and (k + 1) * HOP < min(hi, b + 0.4):
            k += 1
        end = min(hi, k * HOP + args.pad_out, dur)
        segs.append([max(0.0, start), end])
else:
    segs = [[max(0.0, a - args.pad_in), min(dur, b + args.pad_out)] for a, b in spans]

merged = []
for a, b in segs:                                     # padding made two spans touch: merge
    if merged and a < merged[-1][1] + 0.03:
        merged[-1][1] = max(merged[-1][1], b)
    else:
        merged.append([a, b])
segs = merged

if args.plan:
    def text(a, b):
        return " ".join(w["w"] for w in words if w["s"] >= a - 0.05 and w["e"] <= b + 0.05)
    t, kept_s = 0.0, 0.0
    for a, b in segs:
        if a - t > 0.05:
            print(f"CUT  {t:7.2f}-{a:7.2f}  {text(t, a)[:90]}")
        print(f"KEEP {a:7.2f}-{b:7.2f}  {text(a, b)[:90]}")
        kept_s += b - a
        t = b
    if dur - t > 0.05:
        print(f"CUT  {t:7.2f}-{dur:7.2f}  {text(t, dur)[:90]}")
    for u in keep.get("unsure", []):
        print(f"???  {u}")
    snap = "snapped to the audio" if words and not args.no_snap else "plain padding"
    print(f"\n{dur:.1f}s -> {kept_s:.1f}s ({len(segs)} pieces, edges {snap})")
    sys.exit()

target, preview = (args.preview, True) if args.preview else (args.final, False)
if not target:
    sys.exit("give --plan, --preview or --final")
if not preview and is_hdr(args.video):
    sys.exit(f"{args.video} is HDR: run to_sdr.py first and cut --final from the SDR copy.")
fps = video_info(args.video)[2]

aud_in = "1:a:0" if args.audio else "0:a:0"
f = []
for i, (a, b) in enumerate(segs):
    d = b - a
    f.append(f"[0:v:0]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}]")
    f.append(f"[{aud_in}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
             f"afade=t=in:d=0.015,afade=t=out:st={max(0, d - 0.015):.3f}:d=0.015[a{i}]")
f.append("".join(f"[v{i}][a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=1[v][a]")
f.append(f"[v]fps={fps}" + (",scale=-2:480" if preview else "") + "[vo]")

cmd = COOL + ["ffmpeg", "-y", "-v", "error", "-stats", "-i", args.video]
if args.audio:
    cmd += ["-i", args.audio]
cmd += ["-filter_complex", ";".join(f), "-map", "[vo]", "-map", "[a]", "-threads", "4",
        "-pix_fmt", "yuv420p", "-ar", "48000"]
if preview:
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k"]
else:
    # Apple hardware encoder: same quality as x264 (SSIM 0.970 vs 0.969) at ~24x the speed of
    # x264 -preset slow on the efficiency cores, and almost no CPU, so the Mac stays cool.
    cmd += ["-c:v", "h264_videotoolbox", "-q:v", "75", "-profile:v", "high", "-c:a", "aac", "-b:a", "256k",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
cmd += ["-movflags", "+faststart", target]
subprocess.run(cmd, check=True)
print(f"-> {target} ({sum(b - a for a, b in segs):.2f}s, {len(segs)} pieces)")
