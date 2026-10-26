#!/usr/bin/env python3
"""Caption chunks for the composition, timed from words.json (captions are never retyped).

  $PY captions.py <words.json> --out edit/comp [--max-words 3] [--max-chars 16] [--gap 0.3]
                  [--fix "Jon=John"] [--case upper|asis] [--highlight auto|none] [--size 1080x1920]
  $PY captions.py edit/comp/captions.json --out edit/comp     # re-render after editing the json

Writes into --out:
  captions.json  [{"id", "start", "end", "words": [...], "highlight": i or null, "skip": false}]
                 Edit this to regroup, change the highlighted word, or set "skip": true where a
                 name card or graphic replaces the caption; then re-render from it.
  compositions/captions.html
                 the captions scene: one <div class="clip cap"> per caption, the highlighted
                 word wrapped in <span class="k">, and its own paused timeline with one pop-in
                 per caption. Mount it in index.html with the host line this prints
                 (data-track-kind="captions", so Studio shows them as one captions track).
Style .cap / .cap-in / .k in that file's <style> block from the style file. A re-run keeps the
<style> block already in the file and rewrites only the captions and their timeline.

Chunks break at --max-words, --max-chars, sentence punctuation, and pauses over --gap s.
Each caption ends at the next caption's start or 0.35 s after its last word, whichever is first.
--fix replaces misheard words (names Whisper got wrong); use the spelling the user confirmed.
"""
import argparse
import json
import math
import re
from pathlib import Path

STOP = set("a an and are as at be but by for from had has have he her his i i'm if in into is it "
           "its it's just me my of on or our she so than that the their them then there they this "
           "to too up us was we were what when which who will with you your".split())

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("--out", required=True)
ap.add_argument("--max-words", type=int, default=3)
ap.add_argument("--max-chars", type=int, default=16)
ap.add_argument("--gap", type=float, default=0.3)
ap.add_argument("--fix", action="append", default=[], help="Wrong=Right, may repeat")
ap.add_argument("--case", default="upper", choices=["upper", "asis"])
ap.add_argument("--highlight", default="auto", choices=["auto", "none"])
ap.add_argument("--size", default="1080x1920", help="canvas WxH, the root's data-width/height")
ap.add_argument("--track", type=int, default=5, help="Studio lane of the captions host")
ap.add_argument("--tail", type=float, default=0.35)
args = ap.parse_args()
out = Path(args.out)
(out / "compositions").mkdir(parents=True, exist_ok=True)
W, H = (int(v) for v in args.size.lower().split("x"))


def display(w):
    w = re.sub(r"^[^\w']+|[^\w']+$", "", w)
    return w.upper() if args.case == "upper" else w


data = json.load(open(args.src))
if "captions" in data:
    caps = data["captions"]
else:
    fixes = dict(f.split("=", 1) for f in args.fix)
    words = []
    for w in data["words"]:
        core = re.sub(r"^[^\w']+|[^\w']+$", "", w["w"])
        words.append({**w, "w": w["w"].replace(core, fixes[core]) if core in fixes else w["w"]})
    groups, cur = [], []
    for i, w in enumerate(words):
        if cur:
            text = " ".join(display(x["w"]) for x in cur + [w])
            pause = w["s"] - cur[-1]["e"]
            if (len(cur) >= args.max_words or len(text) > args.max_chars or pause > args.gap
                    or re.search(r"[.?!,;:]$", cur[-1]["w"])):
                groups.append(cur)
                cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    caps = []
    for n, g in enumerate(groups):
        hl = None
        if args.highlight == "auto":   # key words only: long content words or acronyms (AI, SEO)
            def strong(w):
                core = re.sub(r"^[^\w']+|[^\w']+$", "", w)
                acronym = core.isupper() and 2 <= len(core) <= 5
                return core.lower() not in STOP and (len(core) >= 6 or acronym)
            picks = [(len(w["w"]), k) for k, w in enumerate(g) if strong(w["w"])]
            hl = max(picks)[1] if picks else None
        caps.append({"id": f"cap{n:02d}", "start": g[0]["s"], "end": None,
                     "words": [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in g],
                     "highlight": hl, "skip": False})
    for n, c in enumerate(caps):
        end = c["words"][-1]["e"] + args.tail
        if n + 1 < len(caps):
            end = min(end, caps[n + 1]["start"])
        c["end"] = round(max(end, c["start"] + 0.25), 3)

# Starter look; the style file's fonts and colours replace it. Portrait captions sit about
# 600-700 px from the bottom, inside the band platform UI leaves free (HyperFrames captions.md).
STYLE = f"""<style>
    #root {{ position: absolute; inset: 0; }}
    .cap {{ position: absolute; left: 0; right: 0; bottom: {620 if H > W else 100}px; text-align: center; }}
    .cap-in {{ display: inline-block; font-family: "Montserrat"; font-weight: 900; font-size: 76px;
              line-height: 1.05; color: #ffffff; text-shadow: 0 4px 18px rgba(0, 0, 0, 0.45); }}
    .k {{ color: #ffd60a; }}
  </style>"""
scene = out / "compositions" / "captions.html"
if scene.exists():
    kept = re.search(r"<style>.*?</style>", scene.read_text(), re.S)
    STYLE = kept.group(0) if kept else STYLE

html, js = [], []
for c in caps:
    if c.get("skip"):
        continue
    spans = " ".join(f'<span class="k">{display(w["w"])}</span>' if k == c.get("highlight")
                     else f"<span>{display(w['w'])}</span>" for k, w in enumerate(c["words"]))
    html.append(f'    <div id="{c["id"]}" class="clip cap" data-start="{c["start"]:.2f}" '
                f'data-duration="{c["end"] - c["start"]:.2f}" data-track-index="0">'
                f'<div class="cap-in">{spans}</div></div>')
    js.append(f'    tl.fromTo("#{c["id"]} .cap-in", {{scale: 0.85, opacity: 0}}, '
              f'{{scale: 1, opacity: 1, duration: 0.12, ease: "back.out(2)"}}, {c["start"]:.2f});')

scene.write_text(f"""<template>
  {STYLE}
  <div id="root" data-composition-id="captions" data-width="{W}" data-height="{H}">
{chr(10).join(html)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
    window.__timelines["captions"] = tl;
  </script>
</template>
""")
(out / "captions.json").write_text(json.dumps({"captions": caps}, ensure_ascii=False, indent=1))
for c in caps:
    words = [display(w["w"]) for w in c["words"]]
    if c.get("highlight") is not None:
        words[c["highlight"]] = f"[{words[c['highlight']]}]"
    print(f"{c['id']} {c['start']:6.2f}-{c['end']:6.2f}  {' '.join(words)}{'  (skip)' if c.get('skip') else ''}")
dur = math.ceil(max([c["end"] for c in caps] or [1]) * 10) / 10
print(f"-> {out}/captions.json, compositions/captions.html "
      f"({sum(not c.get('skip') for c in caps)} captions)")
print("host for index.html (set data-duration to the root's):")
print(f'  <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" '
      f'data-start="0" data-duration="{dur}" data-track-index="{args.track}" data-track-kind="captions" '
      f'data-width="{W}" data-height="{H}" style="z-index:4"></div>')
