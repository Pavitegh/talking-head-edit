# talking-head-edit

A [Claude Code](https://claude.com/claude-code) skill that edits a raw talking-head recording
into a finished vertical short, entirely inside Claude Code, with no editing app.

Record yourself talking to camera (retakes, pauses and all), drop the file in a folder, and
say "edit this video". Claude learns your style from your past videos, cuts the retakes,
storyboards the edit for your approval, takes your notes like an editor, builds captions,
zooms and motion graphics with [HyperFrames](https://github.com/heygen-com/hyperframes),
renders, checks the result, and remembers your corrections for next time.

Inspired by the grosocial.io tutorial
[How to Edit with Claude](https://grosocial.io/tutorials/editing-with-claude).

## Workflow

| Step | What happens | You approve |
|---|---|---|
| 1. Learn style | Measures your reference videos (cuts, pace, captions, colours) and writes style rules | the rules |
| 2. Trim | Word-timed transcript, restart detection, keep the last good take, cut points snapped to the audio, low-res preview, read-back check | cut list + preview |
| 3. Storyboard | Questions first, then one row per beat with real stills and mocked captions and graphics | storyboard |
| 4. Notes | Editor-style rounds; taste notes are saved to your style file | each round |
| 5. Build | Person cut-out, voice levelling (optional noise removal), captions, HyperFrames composition, render, automatic checks | draft |
| 6. Learn | Corrections written back into the style rules | — |

Heavy jobs run one at a time at low priority on the efficiency cores, and video is encoded on
Apple's hardware encoder, so the laptop stays cool.

## What is under the hood

| Job | Tool | Why |
|---|---|---|
| Transcript | [mlx-whisper](https://github.com/ml-explore/mlx-examples) (large-v3-turbo), local | fast on Apple Silicon; a verbatim prompt keeps more fillers and false starts |
| Word timing | loudness envelope check | Whisper often starts words up to 0.5 s early; edges are moved onto the real speech, and sounds Whisper skipped are flagged |
| Retakes | `retakes.py` | finds a run of words that starts again, ignoring punctuation and fillers |
| Cuts | ffmpeg, hardware H.264 | edges snapped to the audio so words are not clipped; 15 ms fades at joins |
| HDR iPhone footage | AVFoundation (`to_sdr.swift`) | Apple's own tone mapping; HDR layers break the cut-out's transparency in HyperFrames |
| Person cut-out | [Robust Video Matting](https://github.com/PeterL1n/RobustVideoMatting) + Apple Vision | RVM keeps hair and beard edges and is steady frame to frame; the Vision mask stops background objects leaking in |
| Noise removal (optional) | [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) | strong speech enhancement; delay-compensated so lips stay in sync |
| Loudness | ffmpeg | -14 LUFS stereo, true peak under -1.5 dBFS |
| Composition and render | [HyperFrames](https://github.com/heygen-com/hyperframes) | HTML + GSAP compositions rendered locally to MP4; every caption and card stays editable in the HyperFrames Studio preview |

Everything runs on your Mac. Nothing is uploaded.

## Requirements

- macOS on Apple Silicon
- Claude Code (desktop app Code tab, CLI or IDE extension)
- ffmpeg with libvpx (`brew install ffmpeg`), Node.js 22+, Xcode command line tools
  (`xcode-select --install`), Python 3.10+
- HyperFrames 0.8.200 or later and its four core skills (`hyperframes`, `hyperframes-cli`,
  `hyperframes-registry`, `media-use`); setup prints the install command if they are missing
  and flags retired HyperFrames skills to remove

## Install

```bash
git clone https://github.com/Pavitegh/talking-head-edit ~/.claude/skills/talking-head-edit
bash ~/.claude/skills/talking-head-edit/scripts/setup.sh --with-denoise
```

`setup.sh` creates `~/.talking-head-edit/` with a Python venv (mlx-whisper, numpy,
onnxruntime), downloads the RVM model and the `deep-filter` binary (both checksum-verified),
and compiles the two Swift helpers. The Whisper model (~1.6 GB) downloads on first use.
Start a new Claude Code session afterwards so the skill is picked up.

## Use

Make a folder with your raw recording, and optionally `refs/mine/` (5-10 of your finished
videos), `refs/others/` (1-2 videos whose editing you like), `sfx/` and `music/`. Open it in
Claude Code and say "edit this video", or run `/talking-head-edit`.

Your style rules are saved in `~/.claude/talking-head-edit/styles/` and reused for every video.

## Layout

```
SKILL.md                    the workflow Claude follows
references/                 storyboard format, notes guide, style template, HyperFrames layers
scripts/
  setup.sh                  one-time setup and health check
  common.py                 shared paths and helpers
  transcribe.py             word-timed transcript, edges checked against the audio
  retakes.py                restart / repeated-take finder
  cut.py                    cut list -> preview / final cut from the original
  sync_audio.py             line up a separate recorder track
  to_sdr.py, to_sdr.swift   iPhone HDR (HLG) -> SDR
  matte.py                  cut-out (RVM + Vision hybrid) and blurred background
  person_matte.swift        Apple Vision person mask
  voice.py                  noise removal (optional) and loudness
  captions.py               caption chunks -> HyperFrames captions scene
  refs.py                   measure reference videos
  frames.py                 stills and contact sheets
  qa.py                     draft checks
```

## Limits

Claude sees stills, transcripts and measurements, not motion or sound, so the final watch is
yours. Mattes treat everyone in frame as one foreground. A breath right before the first word
is left in rather than risk clipping a soft consonant; the read-back check flags it.

## Licences

No licence is set yet for this skill's own files (add a LICENSE before publishing). Downloaded at setup: Robust Video Matting model
(GPL-3.0), DeepFilterNet binary (MIT / Apache-2.0). HyperFrames is Apache-2.0.
