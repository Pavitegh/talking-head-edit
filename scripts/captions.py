#!/usr/bin/env python3
"""Caption chunks for the composition, timed from words.json (captions are never retyped).

  $PY captions.py <words.json> --out edit/comp [--max-words 3] [--max-chars 16] [--gap 0.3]
                  [--fix "Jon=John"] [--case upper|asis] [--highlight auto|none]
  $PY captions.py edit/comp/captions.json --out edit/comp     # re-render after editing the json

Writes into --out:
  captions.json  [{"id", "start", "end", "words": [...], "highlight": i or null, "skip": false}]
                 Edit this to regroup, change the highlighted word, or set "skip": true where a
                 name card or graphic replaces the caption; then re-render from it.
  captions.html  one <div class="clip cap"> per caption (data-start / data-duration / track),
                 the highlighted word wrapped in <span class="k">. Paste inside the root.
  captions.js    one GSAP pop-in line per caption for the paused timeline `tl`.
Style .cap / .cap-in / .k in the composition's CSS from the style file.

Chunks break at --max-words, --max-chars, sentence punctuation, and pauses over --gap s.
Each caption ends at the next caption's start or 0.35 s after its last word, whichever is first.
--fix replaces misheard words (names Whisper got wrong); use the spelling the user confirmed.
"""
import argparse
import json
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
ap.add_argument("--track", type=int, default=5)
ap.add_argument("--tail", type=float, default=0.35)
args = ap.parse_args()
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)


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

html, js = [], []
for c in caps:
    if c.get("skip"):
        continue
    spans = " ".join(f'<span class="k">{display(w["w"])}</span>' if k == c.get("highlight")
                     else f"<span>{display(w['w'])}</span>" for k, w in enumerate(c["words"]))
    html.append(f'<div id="{c["id"]}" class="clip cap" data-start="{c["start"]:.2f}" '
                f'data-duration="{c["end"] - c["start"]:.2f}" data-track-index="{args.track}">'
                f'<div class="cap-in">{spans}</div></div>')
    js.append(f'tl.fromTo("#{c["id"]} .cap-in", {{scale: 0.85, opacity: 0}}, '
              f'{{scale: 1, opacity: 1, duration: 0.12, ease: "back.out(2)"}}, {c["start"]:.2f});')

(out / "captions.json").write_text(json.dumps({"captions": caps}, ensure_ascii=False, indent=1))
(out / "captions.html").write_text("\n".join(html) + "\n")
(out / "captions.js").write_text("\n".join(js) + "\n")
for c in caps:
    words = [display(w["w"]) for w in c["words"]]
    if c.get("highlight") is not None:
        words[c["highlight"]] = f"[{words[c['highlight']]}]"
    print(f"{c['id']} {c['start']:6.2f}-{c['end']:6.2f}  {' '.join(words)}{'  (skip)' if c.get('skip') else ''}")
print(f"-> {out}/captions.json, captions.html, captions.js ({sum(not c.get('skip') for c in caps)} captions)")
