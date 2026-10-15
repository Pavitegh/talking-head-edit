#!/usr/bin/env python3
"""Word-timed transcript with local mlx-whisper. Nothing leaves this Mac.

  ~/.instagram-analysis-env/bin/python transcribe.py <video> [--out DIR] [--pause 0.6]

Writes into DIR (default: <video's folder>/edit/<video stem>/):
  words.json       [{"w": word, "s": start, "e": end}, ...] plus language
  transcript.txt   one line per segment: "[12.34-15.80] text", with
                   "  ~ pause 1.8s ~" lines for gaps longer than --pause.
Read transcript.txt to find retakes; use words.json for exact cut points.
"""
import argparse
import json
import os
from pathlib import Path

os.nice(15)  # keep the Mac cool
import mlx_whisper  # noqa: E402

MODEL = "mlx-community/whisper-large-v3-turbo"

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--out")
ap.add_argument("--pause", type=float, default=0.6)
ap.add_argument("--language", help="force a language code, e.g. en, hi, pa")
args = ap.parse_args()

video = Path(args.video).resolve()
out = Path(args.out) if args.out else video.parent / "edit" / video.stem
out.mkdir(parents=True, exist_ok=True)

res = mlx_whisper.transcribe(str(video), path_or_hf_repo=MODEL, word_timestamps=True,
                             language=args.language, condition_on_previous_text=False)

words, lines, prev_end = [], [], 0.0
for seg in res["segments"]:
    seg_words = [w for w in seg.get("words", []) if w["word"].strip()]
    if not seg_words:
        continue
    gap = seg_words[0]["start"] - prev_end
    if gap > args.pause:
        lines.append(f"  ~ pause {gap:.1f}s ~")
    for w in seg_words:
        words.append({"w": w["word"].strip(), "s": round(w["start"], 3), "e": round(w["end"], 3)})
    lines.append(f"[{seg_words[0]['start']:.2f}-{seg_words[-1]['end']:.2f}] {seg['text'].strip()}")
    prev_end = seg_words[-1]["end"]

(out / "words.json").write_text(json.dumps({"language": res.get("language"), "words": words},
                                           ensure_ascii=False, indent=0))
(out / "transcript.txt").write_text("\n".join(lines) + "\n")
print(f"{len(words)} words, {len(lines)} lines, language={res.get('language')}")
print(f"-> {out}/transcript.txt")
