#!/usr/bin/env python3
"""Find restarts and repeated takes in a word-timed transcript.

  $PY retakes.py edit/raw/words.json

Looks for a run of words that starts again a little later ("so today I want to show you -
so today I want to show you how ..."), ignoring punctuation and fillers, because Whisper often
glues a retake onto the same sentence. For each hit it prints the earlier attempt (cut it) and
where the retry starts (keep from there):

  RETAKE  cut  [0.00-2.31] "So today I want to show you -"
          keep [2.31-6.13] "So today I want to show you how I edit ..."

A starting point for keep.json, not a decision: read transcript.txt as well. A repeated phrase
can be deliberate (a callback, a list), and a heavily reworded retake can be missed.
"""
import json
import re
import sys
from difflib import SequenceMatcher

FILLERS = {"um", "umm", "uh", "uhh", "erm", "er", "ah", "hmm", "mm"}
STOP = set("a an and are as at be but by do for from how i i'm i'll in is it it's me my of on or "
           "so that the this to was we what with you your".split())
WIN, LOOKBACK = 5, 25


def find_restarts(words, lookback=LOOKBACK):
    """[(first attempt start, retry start)] as indexes into `words` ({w, s, e} dicts)."""
    toks = [(re.sub(r"[^\w']", "", w["w"].lower()), i) for i, w in enumerate(words)]
    toks = [(n, i) for n, i in toks if n and n not in FILLERS]
    seq = [t for t, _ in toks]

    def boundary(j):
        """A retry starts after a break: punctuation or a dash, a pause, or a filler."""
        k = toks[j][1]
        if k == 0:
            return True
        prev = words[k - 1]
        filler = re.sub(r"[^\w']", "", prev["w"].lower()) in FILLERS
        return filler or bool(re.search(r"[.,!?;:\-–—]$", prev["w"])) or words[k]["s"] - prev["e"] > 0.25

    def same_line(i, j):
        a, b = seq[i:i + WIN], seq[j:j + WIN]
        sm = SequenceMatcher(None, a, b)
        same = [w for m in sm.get_matching_blocks() for w in a[m.a:m.a + m.size]]
        return len(same) >= 3 and len([w for w in same if w not in STOP]) >= 2 and sm.ratio() >= 0.6

    hits = []                               # [first attempt start, retry start] in toks
    for j in range(1, len(seq)):
        if not boundary(j):
            continue
        starts = [i for i in range(max(0, j - lookback), j - 1) if seq[i] == seq[j] and same_line(i, j)]
        if not starts:
            continue
        if hits and hits[-1][1] in starts:  # the retry was itself restarted: extend the cut
            hits[-1][1] = j
            continue
        starts = [i for i in starts if not hits or i >= hits[-1][1]]   # ignore the last retry's own words
        if starts:
            hits.append([min(starts), j])   # earliest start = the whole abandoned attempt
    return [(toks[i][1], toks[j][1]) for i, j in hits]


def main():
    words = json.load(open(sys.argv[1]))["words"]

    def say(a, b):
        return " ".join(w["w"] for w in words[a:b])

    hits = find_restarts(words)
    if not hits:
        print("No restarts found. Still read transcript.txt for reworded retakes.")
    for a, b in hits:
        end = min(len(words), b + 12)
        print(f'RETAKE  cut  [{words[a]["s"]:.2f}-{words[b - 1]["e"]:.2f}] "{say(a, b)[:80]}"')
        print(f'        keep [{words[b]["s"]:.2f}-...] "{say(b, end)[:80]} ..."\n')


if __name__ == "__main__":
    main()
