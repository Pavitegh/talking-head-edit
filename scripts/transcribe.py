#!/usr/bin/env python3
"""Word-timed transcript with local mlx-whisper, checked against the audio. Nothing leaves the Mac.

  $PY transcribe.py <video or audio> [--out DIR] [--pause 0.6] [--language en] [--no-verbatim]

Writes into DIR (default: <file's folder>/edit/<file stem>/):
  words.json       {"language", "words": [{"w": word, "s": start, "e": end}, ...]}
  transcript.txt   one line per segment: "[12.34-15.80] text", plus
                   "  ~ pause 1.8s ~"  for silent gaps longer than --pause, and
                   "  ~ sound 0.3s at 7.20 (not in transcript) ~"  where the audio has speech-level
                   sound that Whisper did not write down (often an "um", a false start or a breath).

Two fixes over plain Whisper:
- Verbatim prompt (English): Whisper tends to drop fillers and false starts, which are exactly
  what a retake cut needs to see. A filler-style prompt makes it keep more of them.
- Word edges checked against the loudness envelope: Whisper often starts a word up to ~0.5 s
  early (inside the silence before it) or ends it late. Edges that sit in silence are moved
  inward to where the sound is, so cut points and captions line up with the speech.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import envelope, speech_threshold  # noqa: E402

os.nice(15)
import mlx_whisper  # noqa: E402

MODEL = "mlx-community/whisper-large-v3-turbo"
VERBATIM_PROMPT = "Umm, so, uh, I- I mean, like, hmm. Okay, so, um, here's the- the thing."
HOP = 0.01

ap = argparse.ArgumentParser()
ap.add_argument("media")
ap.add_argument("--out")
ap.add_argument("--pause", type=float, default=0.6)
ap.add_argument("--language", help="force a language code, e.g. en, hi, pa, es")
ap.add_argument("--no-verbatim", action="store_true", help="plain Whisper, no filler prompt")
args = ap.parse_args()

media = Path(args.media).resolve()
out = Path(args.out) if args.out else media.parent / "edit" / media.stem
out.mkdir(parents=True, exist_ok=True)


def whisper(lang, prompt):
    return mlx_whisper.transcribe(str(media), path_or_hf_repo=MODEL, word_timestamps=True,
                                  language=lang, initial_prompt=prompt,
                                  condition_on_previous_text=False)


lang = args.language
res = None
if not lang and not args.no_verbatim:
    res = whisper(None, None)          # detect the language without biasing it toward English
    lang = res.get("language")
if lang == "en" and not args.no_verbatim:
    res = whisper("en", VERBATIM_PROMPT)
elif res is None:
    res = whisper(lang, None)

db = envelope(media)
thr, floor, speech = speech_threshold(db)
loud = db >= thr


def frame(t):
    return min(len(db) - 1, max(0, int(round(t / HOP))))


def refine(s, e):
    """Move a word's edges inward when they sit in silence. Never outward."""
    a, b = frame(s), frame(e)
    if b - a < 3:
        return s, e
    if not loud[a]:
        hits = [j for j in range(a, b) if loud[j]]
        if hits and (b - hits[0]) * HOP >= 0.05:
            s = max(s, hits[0] * HOP - 0.02)
    if not loud[min(b, len(db) - 1)]:
        hits = [j for j in range(frame(s), b) if loud[j]]
        if hits and (hits[-1] - frame(s)) * HOP >= 0.05:
            e = min(e, (hits[-1] + 1) * HOP + 0.02)
    return round(s, 3), round(e, 3)


def sounds(a, b):
    """Runs of speech-level sound of 0.15 s or more strictly inside a gap."""
    found, start = [], None
    for j in range(frame(a + 0.03), frame(b - 0.03)):
        if loud[j] and start is None:
            start = j
        elif not loud[j] and start is not None:
            if (j - start) * HOP >= 0.15:
                found.append((start * HOP, (j - start) * HOP))
            start = None
    if start is not None and (frame(b - 0.03) - start) * HOP >= 0.15:
        found.append((start * HOP, (frame(b - 0.03) - start) * HOP))
    return found


words, lines, prev_end, moved = [], [], 0.0, 0
for seg in res["segments"]:
    seg_words = []
    for w in seg.get("words", []):
        if not w["word"].strip():
            continue
        s, e = refine(w["start"], w["end"])
        moved += abs(s - w["start"]) > 0.1 or abs(e - w["end"]) > 0.1
        seg_words.append({"w": w["word"].strip(), "s": s, "e": e})
    if not seg_words:
        continue
    first = seg_words[0]["s"]
    for t, d in sounds(prev_end, first):
        lines.append(f"  ~ sound {d:.2f}s at {t:.2f} (not in transcript) ~")
    if first - prev_end > args.pause:
        lines.append(f"  ~ pause {first - prev_end:.1f}s ~")
    words += seg_words
    lines.append(f"[{first:.2f}-{seg_words[-1]['e']:.2f}] {' '.join(w['w'] for w in seg_words)}")
    prev_end = seg_words[-1]["e"]
for t, d in sounds(prev_end, len(db) * HOP):
    lines.append(f"  ~ sound {d:.2f}s at {t:.2f} (not in transcript) ~")

(out / "words.json").write_text(json.dumps({"language": lang, "words": words},
                                           ensure_ascii=False, indent=0))
(out / "transcript.txt").write_text("\n".join(lines) + "\n")
print(f"{len(words)} words, {len(lines)} lines, language={lang}, "
      f"{moved} word edges moved >0.1 s onto the speech (room tone {floor:.0f} dB, speech {speech:.0f} dB)")
print(f"-> {out}/transcript.txt")
if words:   # on a cut file these show dead air or a breath at the very start / end
    lead, tail = words[0]["s"], len(db) * HOP - words[-1]["e"]
    if lead > 0.3:
        print(f"note: {lead:.2f}s before the first word (breath or room tone?)")
    if tail > 0.5:
        print(f"note: {tail:.2f}s after the last word")
