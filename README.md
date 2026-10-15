# talking-head-edit

A Claude Code skill that edits a raw talking-head recording into a finished vertical short,
entirely inside Claude Code, with no editing app.

It learns your style from your own finished videos, trims retakes and pauses from a
word-timed local Whisper transcript, builds a storyboard from real stills for approval, takes
editor-style notes, cuts you out of every frame with macOS person segmentation, builds
captions, zooms and motion graphics with [HyperFrames](https://github.com/heygen-com/hyperframes),
renders, checks frames, and saves every correction so the next video starts where this one ended.

Based on the grosocial.io tutorial
[How to Edit with Claude](https://grosocial.io/tutorials/editing-with-claude).

## Workflow

| Step | What happens | Approval gate |
|---|---|---|
| 1. Learn style | Measures reference videos, writes style rules | rules shown |
| 2. Trim | Transcript, keep last good take, cut list, low-res preview, read-back | cut list + preview |
| 3. Storyboard | Questions first, then one row per beat with real stills and mocked graphics | storyboard |
| 4. Notes | Editor-style rounds; taste notes go into the style file | each round |
| 5. Build | Person cut-out, HyperFrames composition, render, frame checks | draft |
| 6. Learn | Corrections written back into the style rules | — |

Heavy jobs run one at a time at background priority so the Mac stays cool.

## Requirements

- macOS on Apple Silicon (person segmentation and mlx-whisper)
- Claude Code (desktop app Code tab or CLI)
- ffmpeg with libvpx (`brew install ffmpeg`), Node.js 22+, Xcode command line tools (`swiftc`)
- HyperFrames skills: `npx skills add heygen-com/hyperframes -g -a claude-code`

## Install

```bash
git clone https://github.com/Pavitegh/talking-head-edit ~/.claude/skills/talking-head-edit
bash ~/.claude/skills/talking-head-edit/scripts/setup.sh
```

`setup.sh` installs mlx-whisper into a venv, checks ffmpeg/Node/HyperFrames, and compiles the
two Swift helpers into `scripts/bin/` (not committed).

## Use

Make a folder with your raw recording, `refs/mine/` (5-10 of your finished videos) and
`refs/others/` (1-2 videos whose editing you like). Open it in Claude Code and say
"edit this video", or run `/talking-head-edit`.

## Layout

```
SKILL.md                    the workflow Claude follows
references/                 storyboard format, notes guide, style template, HyperFrames layers
scripts/
  setup.sh                  one-time setup and checks
  transcribe.py             word-timed transcript (mlx-whisper, local)
  cut.py                    cut list -> preview / final cut from the original
  sync_audio.py             line up a separate recorder track
  to_sdr.py, to_sdr.swift   convert iPhone HDR (HLG) footage to SDR
  person_matte.swift        per-frame person matte (Apple Vision)
  matte.py                  matte -> alpha cut-out + blurred background
  refs.py                   measure reference videos (cuts, pace, frame sheets)
  frames.py                 stills and contact sheets
  qa.py                     draft checks: black edges/frames, first frame, loudness
```

Limits: Claude sees stills and transcripts, not motion or sound, so the final watch is yours.
The Vision mask is soft at hair edges and treats everyone in frame as one person.
