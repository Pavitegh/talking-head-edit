---
name: talking-head-edit
description: Edits a raw talking-head recording into a finished short-form video entirely inside Claude Code, with no editing app. Learns the creator's style from their own finished videos and saves it as rules; trims retakes, false starts, fillers and pauses from a local word-timed transcript checked against the audio (cut list approved first, low-res preview, final cut from the original); syncs a separately recorded audio file; cleans and levels the voice; builds a line-by-line storyboard from real stills for approval; takes editor-style notes over several rounds; cuts the person out of every frame with a video matting model; builds motion graphics, captions, zooms and sound with HyperFrames; renders, checks frames and loudness, and writes every correction back into the style rules so the next video starts where this one ended. Use whenever the user wants to edit, cut, trim, caption, storyboard or add motion graphics to a talking-head, vlog, face-cam, reel, short or TikTok recording of themselves, wants retakes or pauses removed, wants their editing style learned, or mentions editing with Claude, HyperFrames, or a raw clip they recorded. Prefer this over general video or caption skills (including the HyperFrames skills) when the job is editing the user's own recording end to end; it uses them as tools inside this workflow. Not for generating video from nothing.
---

# Talking-head edit

Turns one raw recording into an edited short the way a human editor would: learn the style,
trim, storyboard, take notes, build, check, learn. Inspired by the grosocial.io tutorial
"How to Edit with Claude", with tested scripts for every mechanical step.

## Rules that shape everything

**Approval gates.** Nothing irreversible or slow happens without the user saying go. There are
three gates: the cut list (step 2), the storyboard (step 3), and the draft (step 5). Ask
questions a few at a time, then wait.

**Keep the computer cool.** One heavy job at a time. Every script runs at low priority on the
efficiency cores, and video is encoded on Apple's hardware encoder where quality allows. Before
each heavy step, say how long it will take (timing table). Run long jobs in the background. If
the user says **pause** or **stop**, stop every running job at once (stop the background task,
or `pkill -f` the script) and say what was stopped and how to resume. If the user is in a
hurry, `export TALKING_HEAD_EDIT_SPEED=fast` lets the scripts use the performance cores.

**Original in, original out.** Never edit the raw file. Previews are low-res; every final
render goes back to the original file (or `trimmed.mp4`, which was cut from the original).
iPhone footage is usually HDR (HLG): then the SDR working copy `edit/raw/source_sdr.mov` made by
`to_sdr.py` counts as the original (step 2.0), and the raw file still stays untouched.

**You cannot watch or listen.** You see stills, transcripts and measurements. Say so in every
draft message: the user does the final check of motion, timing and sound.

**Real people need real, licensed images.** Never generate a likeness of a real person.
Use footage or photos the user supplies or that are clearly licensed; ask when unsure.
Sound effects and music come from the user's own library (`sfx/`, `music/` in the folder) or
a source they approve. Do not download from random sites.

## Paths

```bash
S=~/.claude/skills/talking-head-edit/scripts     # the scripts
PY=~/.talking-head-edit/venv/bin/python          # their Python (made by setup.sh)
```

Every `.py` script runs as `$PY $S/<script>.py`. Tools live in `~/.talking-head-edit/`; style
files in `~/.claude/talking-head-edit/styles/`.

## Folder layout

The user opens one folder in Claude Code. Expected input, then what this skill creates:

```
<project>/
  raw.mp4 (any name)       the untrimmed recording
  audio.wav (optional)     separate recorder audio
  refs/mine/               5-10 of the user's finished videos (optional)
  refs/others/             1-2 videos by others whose editing they like (optional)
  sfx/, music/ (optional)  their sound library
  CLAUDE.md                imports the style file + project notes        (step 1)
  edit/
    raw/      source_sdr.mov (HDR only), words.json, transcript.txt, keep.json,
              preview.mp4, readback/, trimmed.mp4                             (step 2)
    refs/     per-video hook.jpg, sheet.jpg, stats.json, summary.md           (step 1)
    storyboard/  words.json, transcript.txt, stills/, storyboard.md/.html     (step 3)
    layers/   matte.mp4, cutout.webm, background.mp4                         (step 5)
    comp/     the HyperFrames project: index.html, compositions/ (captions and
              graphics scenes), assets/ (layers, voice.wav), captions.json   (step 5)
    qa/       qa.txt, first.jpg, sheet.jpg                                   (step 5)
    drafts/   draft-01.mp4, draft-02.mp4 ...
```

## Timing

Measured on an Apple M4 laptop at the default low priority, for a 13-17 s clip:

| Step | Time | Scales as |
|---|---|---|
| to_sdr.py (HDR -> SDR ProRes) | 2 s | ~8x faster than real time |
| transcribe.py, `--language` given | 4 s | mostly model load; first ever run downloads ~1.6 GB |
| transcribe.py, language detected first | 18 s | two passes |
| retakes.py, captions.py, voice.py | under 1 s each | |
| cut.py --preview / --final | 4 s / 6 s | 2-3x faster than real time |
| matte.py, hybrid engine | 73 s | ~5.5x slower than real time |
| HyperFrames render, `--quality draft --workers 2` | 20-26 s | ~1.6-2x slower than real time; heavy 3D slower |

Record each video's real render time in the style file.

## Workflow

### 0. Setup (first time, and whenever something is missing)

```bash
bash ~/.claude/skills/talking-head-edit/scripts/setup.sh                 # required
bash ~/.claude/skills/talking-head-edit/scripts/setup.sh --with-denoise  # + noise removal
```

Needs macOS on Apple Silicon, ffmpeg with libvpx (`brew install ffmpeg`), Node 22+, Xcode
command line tools, Python 3.10+. It makes `~/.talking-head-edit/` with a venv (mlx-whisper,
numpy, onnxruntime), downloads the Robust Video Matting model (15 MB, checksum-verified),
compiles two small Swift tools (`person_matte`: Apple Vision person segmentation; `to_sdr`:
AVFoundation HDR->SDR tone mapping, since many ffmpeg builds lack zscale), and with
`--with-denoise` downloads DeepFilterNet's official `deep-filter` binary (checksum-verified).
Tell the user what it installed.

If it reports HyperFrames skills missing or out of date, ask before installing them (HeyGen's
open-source HyperFrames, Apache 2.0, renders locally with Chrome + FFmpeg). HyperFrames now
ships four core skills; install those as skills, not also as a plugin (both at once loads every
HyperFrames skill twice):

```bash
cd /tmp && npx -y skills@latest add heygen-com/hyperframes -g -a claude-code -y \
  -s hyperframes -s hyperframes-cli -s hyperframes-registry -s media-use
```

If setup lists **retired** HyperFrames skills (`hyperframes-core`, `hyperframes-animation`,
`hyperframes-audio`, `hyperframes-keyframes`, `embedded-captions`, `talking-head-recut`, ...),
they are from before HyperFrames merged them into `hyperframes`; they teach old syntax and
claim video requests. Ask, then remove the ones it lists:
`cd /tmp && npx -y skills@latest remove -g -y -s <name> -s <name> ...`.

New skills load in the next session. The CLI runs through `npx -y hyperframes` (no install);
`init` pins its version in the project's `package.json`. Always
`export HYPERFRAMES_SKIP_SKILLS=1` before `hyperframes init`, otherwise init installs the core
skills when it finds them missing.

This skill drives the order of work; the HyperFrames skills are the authority on syntax:
`hyperframes` (the contract in its SKILL.md, read before writing HTML; `references/format.md`
for scenes and media, `captions.md`, `overlays.md` for cards over a talking head, `motion.md`
for eases and punch-ins, `types/vertical.md` for 9:16), `hyperframes-cli` (check, snapshot,
preview, render, timeline, history), `media-use` (`references/mixing.md` for SFX/music fades
and ducking), `hyperframes-registry` (search it before hand-building a named effect or caption
style). Read `references/hyperframes-layers.md` for how this skill stacks the layers.

### 1. Learn the style

1. Look for an existing style file in `~/.claude/talking-head-edit/styles/`. If one fits this
   user/channel, reuse it, show its key rules in five lines, and ask if anything changed.
2. **No references yet** (first video): say so, ask the few style questions that matter
   (highlight colour, background blur, graphics vs. captions only, music/SFX), and write a
   *starter* style file with every untested rule marked (guess). Skip refs.py; the notes
   rounds fill in the real style. Otherwise measure the references:
   ```bash
   $PY $S/refs.py refs --out edit/refs --transcribe
   ```
   Then **look** at every `hook.jpg` and `sheet.jpg` and read `summary.md`. Note: how they cut
   (avg shot length, jump cuts, punch-in zooms), caption position, size, font feel, case,
   highlight colour, words per caption, brand colours, what appears on screen and when (b-roll,
   screenshots, cards, emoji, 3D), how the first 2 seconds hook, pace (words/min), framing
   (does the shot stay 9:16? empty space around the speaker?). Separate the user's own habits
   (`refs/mine`) from things they admire (`refs/others`).
3. Write the style file from `references/style-template.md` to
   `~/.claude/talking-head-edit/styles/<channel>.md`, and a project `CLAUDE.md` that imports it:
   ```markdown
   @~/.claude/talking-head-edit/styles/<channel>.md

   # This video
   - Raw file: raw.mp4 ...
   ```
   Every rule cites what it was seen in (e.g. "captions lower third, yellow keyword — seen in
   all 7 of mine"). Mark guesses as guesses. Record the speaker's language and the confirmed
   spelling of their name and brand.

### 2. Trim first (gate 1)

0. **Check the colour first.** iPhones record HDR (HLG, BT.2020) by default. HDR-tagged layers
   push HyperFrames into its HDR render path, which drops the cut-out's alpha: the render
   shows a sharp background and no graphics behind the speaker (snapshots still look fine,
   so this is easy to miss), and it renders ~6x slower. Make an SDR working copy:
   ```bash
   $PY $S/to_sdr.py raw.MOV edit/raw/source_sdr.mov
   ```
   It prints `SDR ... use raw.MOV` when nothing is needed. If it converted, use
   `edit/raw/source_sdr.mov` as `<raw>` for every `cut.py` call below (`--final` and `matte.py`
   refuse HDR). Tell the user in one line: the edit is SDR, as most viewers see it on
   Instagram/TikTok.
1. If there is a separate recorder file, sync it and use it as the audio:
   ```bash
   $PY $S/sync_audio.py <raw> audio.wav edit/raw/synced.wav
   ```
   Confidence under ~5 means the match is doubtful: say so.
2. Transcribe (pass `--language` once it is known; it saves a pass):
   ```bash
   $PY $S/transcribe.py <raw> --out edit/raw --language en
   ```
   For English it prompts Whisper to keep fillers and false starts, and it moves word edges
   that Whisper placed in silence onto the actual speech. `transcript.txt` also marks
   `~ sound 0.3s at 7.20 (not in transcript) ~` where the audio has speech-level sound that
   Whisper left out: often an "um", a false start, a breath or a dropped word. Treat those as
   candidates to cut, and listen-check them in the preview.
3. Find retakes, then decide:
   ```bash
   $PY $S/retakes.py edit/raw/words.json
   ```
   It lists restarts (the same run of words starting again) with the earlier attempt to cut.
   Read `transcript.txt` too: keep the **last complete take** of every line, and cut false
   starts, fillers that break a sentence ("um", "so yeah", restarts) and long pauses.
   Whisper misspells names: ask the user to confirm every proper name (the style file may
   already have it) and use the confirmed spelling in captions and name cards.
   Write `edit/raw/keep.json` with `from` = first kept word's start and `to` = last kept
   word's end (`words.json` keys: `w`, `s`, `e`), and anything you are unsure about in
   `"unsure"` (format in `cut.py`'s header).
4. Show the cut list and **wait for approval**:
   ```bash
   $PY $S/cut.py <raw> edit/raw/keep.json --plan
   ```
   Cut points are snapped to the audio: an edge moves outward while the speech carries on (a
   trailing "s", a word Whisper ended early) but never into a neighbouring word that is cut.
5. Make the preview (add `--audio edit/raw/synced.wav` if synced), then transcribe it and read
   it back as a conversation: no stray words between sentences, starts on the first real word,
   ends right after the last word.
   ```bash
   $PY $S/cut.py <raw> edit/raw/keep.json --preview edit/raw/preview.mp4
   $PY $S/transcribe.py edit/raw/preview.mp4 --out edit/raw/readback --language en
   ```
   The read-back prints a note when there is more than 0.3 s before the first word or 0.5 s
   after the last (usually a breath, which loudness alone cannot tell from a soft consonant, so
   cut.py leaves it in rather than risk clipping a word). Tighten that piece's `from`/`to` in
   keep.json and repeat until clean. Send the preview and ask the user to watch once and
   listen for stray words and breaths.
6. On approval: `$PY $S/cut.py <raw> edit/raw/keep.json --final edit/raw/trimmed.mp4`.

### 3. Storyboard, not an edit (gate 2)

If the user brings an already trimmed clip, skip step 2 and **do not trim it**: transcribe it
and use it as `trimmed.mp4`.

1. Transcript and stills for every line of the trimmed clip:
   ```bash
   $PY $S/transcribe.py edit/raw/trimmed.mp4 --out edit/storyboard --language en
   $PY $S/frames.py lines edit/raw/trimmed.mp4 edit/storyboard/transcript.txt edit/storyboard/stills
   ```
2. **Ask your questions first**, a few at a time (the goal, the one thing viewers must
   remember, CTA, any footage/screenshots/logos they have, music mood, things to avoid).
3. Build the storyboard per `references/storyboard.md`: one row per beat (split long lines
   into beats at the words where something changes on screen, and grab their stills with
   `frames.py at`) with the real still, a mock of exactly what is on screen (zoom, caption
   with the exact words, graphic, b-roll, 3D element), and the sound effect. Every visual must
   match the words said at that moment. Keep the shape it was shot in (usually 9:16) and use
   the empty space around the speaker.
4. Write `storyboard.md` and `storyboard.html`, open the html, and **wait for approval**.

### 4. Notes rounds

Treat notes like an editor would: apply each one, say what changed, update the storyboard
(or the draft, in step 5), and send it back. Expect about three rounds. See
`references/notes.md` for turning vague notes ("looks cheap", "flat") into concrete changes.
Look at a reference video's frames with refs.py only if the user provides the file or
approves the download.

Every note that is a taste preference, not a one-off fix, goes into the style file's
**Corrections** section right away (dated), so it is not lost if the session ends.

### 5. Build, check, draft (gate 3), learn

On "approved, edit it":

1. Say the plan and the time for each heavy step, then run them one at a time.
   **Cut-out layers:**
   ```bash
   $PY $S/matte.py edit/raw/trimmed.mp4 --out edit/layers --blur 18   # --blur 0: no portrait blur
   ```
   The default `hybrid` engine uses Robust Video Matting (keeps flyaway hair and beard edges,
   steadier frame to frame) limited to a widened Apple Vision person mask (so dark objects
   next to the head do not leak in). `--engine vision` is the tight, model-free fallback.
   Look at a few frames of `matte.mp4` (`frames.py at`): the person white, the background
   black. If it misses hands, hair or props, try `--engine rvm` or `--gate 32`, or keep those
   shots without the cut-out.
   **Voice:**
   ```bash
   $PY $S/voice.py edit/raw/trimmed.mp4 edit/comp/voice.wav             # add --denoise for noisy rooms
   ```
   Levels the voice to -14 LUFS (true peak under -1.5) as stereo. Offer `--denoise` when the
   room is noisy (hum, fan, traffic), and ask the user to listen for a processed sound
   (then `--strength 12`, or drop it).
   **Captions** (use the confirmed spellings):
   ```bash
   $PY $S/captions.py edit/storyboard/words.json --out edit/comp --fix "Misheard=Right"
   ```
   It writes the captions scene `edit/comp/compositions/captions.html` and prints every
   caption with its highlighted word in brackets, then the host line to mount it in
   `index.html`. Match the style file (words per caption via `--max-words`, case, highlight;
   fonts and colours in the scene's `<style>` block), edit `captions.json` where the
   storyboard differs (regroup, move a highlight, `"skip": true` under a name card), and
   re-render it with `$PY $S/captions.py edit/comp/captions.json --out edit/comp` (the
   `<style>` block is kept).
2. Build the HyperFrames composition in `edit/comp/` following `references/hyperframes-layers.md`
   and the `hyperframes` skill. Use the style file's fonts, colours, caption rules and zoom
   habits. Every `<video>` gets `muted`; the voice is the one `<audio>`.
   Run `npx -y hyperframes check --json` and fix every error (the `timeline_track_too_dense`
   warning on the captions scene is expected: HyperFrames keeps every caption in one scene).
   Then check the layout with snapshots at the moment each graphic is fully in and
   mid-motion, before rendering:
   ```bash
   npx -y hyperframes snapshot . --at 0.2,5.6,9.5 --no-end --describe false -o ../qa/snap
   ```
   Always pass `--describe false`: otherwise, when GEMINI_API_KEY is set, it sends the frames
   to Gemini. Snapshots play the composition in the browser, NOT through the render path, so
   they cannot catch render-only problems (lost alpha, HDR). Then render to
   `edit/drafts/draft-NN.mp4` (commands in hyperframes-layers.md).
3. Check before sending:
   ```bash
   $PY $S/qa.py edit/drafts/draft-NN.mp4 --out edit/qa
   ```
   It reports black frames and edges, a black first frame, HDR output, audio/video length
   mismatch, loudness and true peak, long silences. Then **look** at `first.jpg`, `sheet.jpg`
   and stills (`frames.py at`) taken from the **rendered draft** at every graphic's start time.
   If the background is sharp when it should be blurred, or the graphics behind the speaker
   are missing, the cut-out lost its alpha: check the layers for HDR and the render log for
   "HDR auto-promotion"; it must say "No HDR sources detected". If loudness is ~3 dB over
   target, the voice was mono or a video was not `muted`. Also check: the face is
   never covered, captions are readable and spelled right, no black edges, the first frame is
   the video itself (not black, not a title card unless the style says so). Fix and re-render
   anything that fails.
4. Send the draft with: what you checked, anything you know is still wrong, and the reminder
   that you cannot watch motion or hear the mix. Also start the HyperFrames preview
   (`npx -y hyperframes preview --background` in `edit/comp`), check the URL answers, and give
   the project URL (`http://localhost:<port>/#project/comp`): the user can scrub the edit
   there and change any caption, card or timing by hand. Stop it with `preview --stop` when
   the edit is done.
5. Notes → re-render (step 4 loop) until the user approves. If the user edited in the
   preview, their changes are already in the files: re-read what you are about to change
   (`npx -y hyperframes history` lists the recent changes), build on their edits and never
   overwrite them. Re-running captions.py rewrites the captions, so carry their caption
   edits into `captions.json` first.
6. **Learn.** Write every correction from this video into the style file (Corrections,
   dated), promote repeated corrections into the main rules, and record the real render
   time. Tell the user in two or three lines what the next video will do differently.

## What this will not do

- Watch the video in motion or hear the sound mix: the final check is the user's.
- Make up likenesses of real people, or use unlicensed images, music or clips.
- Separate two people in frame: both mattes treat everyone as one foreground.
- Tell a breath from a soft consonant by loudness: leading breaths are left in for the
  read-back to catch rather than risk clipping a word.
