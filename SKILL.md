---
name: talking-head-edit
description: Edits a raw talking-head recording into a finished short-form video entirely inside Claude Code, with no editing app. Learns the creator's style from their own finished videos and saves it as rules, trims retakes, false starts and pauses from a word-timed local Whisper transcript (cut list approved first, low-res preview, final cut from the original), syncs a separately recorded audio file, builds a line-by-line storyboard from real stills for approval, takes editor-style notes over several rounds, cuts the person out of every frame with the Mac's built-in person segmentation, builds motion graphics, captions, zooms and sound with HyperFrames, renders, checks frames, and writes every correction back into the style rules so the next video starts where this one ended. Use whenever the user wants to edit, cut, trim, caption, storyboard or add motion graphics to a talking-head, vlog, face-cam, reel, short or TikTok recording of themselves, wants retakes or pauses removed, wants their editing style learned, or mentions editing with Claude, HyperFrames, or a raw clip they recorded. Not for Money Bites or Tiny Scientists shorts (own skills) and not for generating AI video from nothing (gemini-media). Takes priority over the HyperFrames skills talking-head-recut, embedded-captions and hyperframes for editing the user's own recording end to end; it uses them as tools inside this workflow.
---

# Talking-head edit

Turns one raw recording into an edited short the way a human editor would: learn the style,
trim, storyboard, take notes, build, check, learn. Based on the grosocial.io tutorial
"How to Edit with Claude", with tested scripts for each mechanical step.

## Rules that shape everything

**Approval gates.** Nothing irreversible or slow happens without the user saying go. There are
three gates: the cut list (step 2), the storyboard (step 3), and the draft (step 5). Ask
questions a few at a time, then wait.

**Keep the Mac cool.** One heavy job at a time. Every script already runs at background
priority (`nice` + `taskpolicy -b`). Before each heavy step, say how long it will take
(see the timing table). Run long jobs with `run_in_background`. If the user says **pause**
or **stop**, stop every running job at once (TaskStop / `pkill -f` the script) and say what
was stopped and how to resume.

**Original in, original out.** Never edit the raw file. Previews are low-res; every final
render goes back to the original file (or `trimmed.mp4`, which was cut from the original).
iPhone footage is HDR (HLG): then the SDR working copy `edit/raw/source_sdr.mov` made by
`to_sdr.py` counts as the original (step 2.0), and the raw file still stays untouched.

**You cannot watch or listen.** You see stills and read transcripts. Say so in every
draft message: the user does the final check of motion, timing and sound mix.

**Real people need real, licensed images.** Never generate a likeness of a real person.
Use footage or photos the user supplies or that are clearly licensed; ask when unsure.
Sound effects and music come from the user's own library (`sfx/`, `music/` in the folder) or
a source they approve. Do not download from random sites.

## Folder layout

The user opens one folder in Claude Code. Expected input, then what this skill creates:

```
<project>/
  raw.mp4 (any name)       the untrimmed recording
  audio.wav (optional)     separate recorder audio
  refs/mine/               5-10 of the user's finished videos
  refs/others/             1-2 videos by others whose editing they like
  sfx/, music/ (optional)  their sound library
  CLAUDE.md                imports the style file + project notes        (step 1)
  edit/
    raw/      source_sdr.mov (HDR only), words.json, transcript.txt, keep.json,
              preview.mp4, trimmed.mp4                                        (step 2)
    refs/     per-video hook.jpg, sheet.jpg, stats.json, summary.md           (step 1)
    storyboard/  stills/, storyboard.md, storyboard.html                     (step 3)
    layers/   matte.mp4, cutout.webm, background.mp4                         (step 5)
    comp/     the HyperFrames project                                        (step 5)
    qa/       qa.txt, first.jpg, sheet.jpg                                   (step 5)
    drafts/   draft-01.mp4, draft-02.mp4 ...
```

Scripts are in this skill's `scripts/` folder; call them by full path. Python that imports
Whisper or numpy runs with `~/.instagram-analysis-env/bin/python` (shared env); the rest
with `python3`.

## Timing on this Mac (M4, background priority)

| Step | Speed | 40 s clip |
|---|---|---|
| to_sdr.py (HDR -> SDR ProRes, compiled) | ~8x faster than real time | ~5 s |
| transcribe.py | ~3x faster than real time, model cached | ~15 s |
| cut.py --preview / --final (1080x1920) | ~5x faster / ~2x slower than real time | ~10 s / ~1.5 min |
| matte.py (matte + cutout + blur bg) | ~5.5x slower than real time | ~4 min |
| refs.py per reference video | ~1x real time, +transcribe if asked | ~1 min each |
| HyperFrames render, `-q draft -w 2` | measured 2026-10-14: 13.5 s with blurred bg + alpha cut-out + ~20 graphics/captions took 21-26 s (~1.6-2x real time). An HDR-tagged input took 2 min 36 s (11.5x) AND lost the alpha: always SDR first. 3D/heavy graphics slower; record each video's time in the style file | ~1.5 min |

## Workflow

### 0. Setup (first time, and whenever something is missing)

```bash
bash ~/.claude/skills/talking-head-edit/scripts/setup.sh
```

It checks ffmpeg, Node 22+, mlx-whisper and its model, and compiles the two Mac tools:
`person_matte` (Vision person segmentation) and `to_sdr` (AVFoundation HDR->SDR tone mapping;
this Homebrew ffmpeg has no zscale, so ffmpeg alone cannot tone-map HLG properly).
Tell the user what it installed. If it reports HyperFrames skills missing, ask before
installing them (HeyGen's open-source HyperFrames, Apache 2.0, renders locally with Chrome +
FFmpeg). Install them as skills with `npx skills`, NOT also as a plugin with
`claude plugin install`: doing both loads every HyperFrames skill twice. (Since 2026-10-14
all 21 are installed as symlinks from `~/.agents/skills`; `npx skills update` keeps them
current.) If installing fresh, prefer only the ones this workflow needs:

```bash
cd /tmp && npx -y skills@latest add heygen-com/hyperframes -g -a claude-code -y --copy \
  -s hyperframes -s hyperframes-core -s hyperframes-cli -s hyperframes-animation \
  -s hyperframes-audio -s embedded-captions -s talking-head-recut
```

New skills load in the next session. The CLI itself runs through `npx -y hyperframes`
(no install). Always `export HYPERFRAMES_SKIP_SKILLS=1` before `hyperframes init`, otherwise
init re-checks GitHub and may install the full skill set.

When building, this skill drives the order of work; the HyperFrames skills are the authority
on syntax: `hyperframes-core` (composition contract, read before writing HTML),
`hyperframes-animation` (motion), `hyperframes-audio` (SFX/music mix, ducking),
`embedded-captions` (caption styles, including captions behind the speaker),
`talking-head-recut` (overlay card designs: lower-thirds, callouts, quotes, side panels).
Read `references/hyperframes-layers.md` for how this skill stacks the layers.

### 1. Learn the style

1. Look for an existing style file in `~/.claude/talking-head-edit/styles/`. If one fits this
   user/channel, reuse it, show its key rules in five lines, and ask if anything changed.
2. **No references yet** (first video): say so, ask the few style questions that matter
   (highlight colour, background blur, graphics vs. captions only, music/SFX), and write a
   *starter* style file with every untested rule marked (guess). Skip refs.py. The notes
   rounds then fill in the real style. Otherwise measure the references:
   ```bash
   python3 ~/.claude/skills/talking-head-edit/scripts/refs.py refs --out edit/refs --transcribe
   ```
   Then **look** at every `hook.jpg` and `sheet.jpg` (read them as images) and `summary.md`.
   Note: how they cut (avg shot length, jump cuts, punch-in zooms), caption position, size,
   font feel, case, highlight colour, words per caption, brand colours, what appears on
   screen and when (b-roll, screenshots, cards, emoji, 3D), how the first 2 seconds hook,
   pace (words/min), framing (does the shot stay 9:16? empty space around the speaker?).
   Separate the user's own habits (`refs/mine`) from things they admire (`refs/others`).
3. Write the style file from `references/style-template.md` to
   `~/.claude/talking-head-edit/styles/<channel>.md`, and a project `CLAUDE.md` that imports it:
   ```markdown
   @~/.claude/talking-head-edit/styles/<channel>.md

   # This video
   - Raw file: raw.mp4 ...
   ```
   Every rule cites what it was seen in (e.g. "captions lower third, yellow keyword — seen in
   all 7 of mine"). Mark guesses as guesses.

### 2. Trim first (gate 1)

0. **Check the colour first.** iPhones record HDR (HLG, BT.2020) by default. HDR-tagged layers
   push HyperFrames into its HDR render path, which drops the cut-out's alpha: the render
   shows a sharp background and no graphics behind the speaker (snapshots still look fine,
   so this is easy to miss), and it renders ~6x slower. Make an SDR working copy:
   ```bash
   python3 ~/.claude/skills/talking-head-edit/scripts/to_sdr.py raw.MOV edit/raw/source_sdr.mov
   ```
   It prints `SDR ... use raw.MOV` when nothing is needed. If it converted, use
   `edit/raw/source_sdr.mov` as `<raw>` for every `cut.py` call below (`--final` refuses HDR,
   `matte.py` refuses HDR). Transcribing the raw file is fine either way (same audio).
   Tell the user in one line: the edit is SDR, as most viewers see it on Instagram/TikTok.
1. If there is a separate recorder file, sync it and use it as the audio:
   ```bash
   ~/.instagram-analysis-env/bin/python ~/.claude/skills/talking-head-edit/scripts/sync_audio.py raw.mp4 audio.wav edit/raw/synced.wav
   ```
   Confidence under ~5 means the match is doubtful: say so.
2. Transcribe with word timings:
   ```bash
   ~/.instagram-analysis-env/bin/python ~/.claude/skills/talking-head-edit/scripts/transcribe.py raw.mp4 --out edit/raw
   ```
3. Read `transcript.txt`. Whisper misspells names (it wrote "Simranji" for "Simranjeet"):
   ask the user to confirm every proper name, and use the confirmed spelling in captions and
   name cards, never Whisper's. (`words.json` keys are `w`, `s`, `e`.)
   For every line said more than once keep the **last complete take**.
   Cut false starts, fillers that break a sentence ("um", "so yeah", restarts) and long
   pauses. Use `words.json` for exact boundaries: `from` = first kept word's start,
   `to` = last kept word's end. Write `edit/raw/keep.json` (format in `cut.py`'s header),
   with anything you are unsure about in `"unsure"`.
4. Show the cut list (`--plan`) and **wait for approval**:
   ```bash
   python3 ~/.claude/skills/talking-head-edit/scripts/cut.py raw.mp4 edit/raw/keep.json --words edit/raw/words.json --plan
   ```
5. Make the preview (add `--audio edit/raw/synced.wav` if synced), then re-transcribe it
   and read it back as a conversation: no stray words between sentences, starts on the first
   real word, ends right after the last word. Fix keep.json and repeat until clean.
   ```bash
   python3 .../cut.py raw.mp4 edit/raw/keep.json --preview edit/raw/preview.mp4
   ~/.instagram-analysis-env/bin/python .../transcribe.py edit/raw/preview.mp4 --out edit/raw/readback
   ```
   Send the preview (SendUserFile) and ask the user to watch once and listen for stray words.
6. On approval: `cut.py ... --final edit/raw/trimmed.mp4` (from the original file).

### 3. Storyboard, not an edit (gate 2)

If the user brings an already trimmed clip, skip step 2 and **do not trim it**: transcribe
`--out edit/raw` and use the clip as `trimmed.mp4`.

1. Stills for every line of the trimmed transcript:
   ```bash
   ~/.instagram-analysis-env/bin/python .../transcribe.py edit/raw/trimmed.mp4 --out edit/storyboard
   python3 .../frames.py lines edit/raw/trimmed.mp4 edit/storyboard/transcript.txt edit/storyboard/stills
   ```
2. **Ask your questions first**, a few at a time (the goal, the one thing viewers must
   remember, CTA, any footage/screenshots/logos they have, music mood, things to avoid).
3. Build the storyboard per `references/storyboard.md`: one row per beat (split long lines
   into beats at the words where something changes on screen, and grab their stills with
   `frames.py at`) with the real still,
   a mock of exactly what is on screen (zoom, caption with the exact words, graphic, b-roll,
   3D element), and the sound effect. Every visual must match the words said at that moment.
   Keep the shape it was shot in (usually 9:16) and use the empty space around the speaker.
4. Write `storyboard.md` and `storyboard.html`, open the html (`open edit/storyboard/storyboard.html`),
   and **wait for approval**.

### 4. Notes rounds

Treat notes like an editor would: apply each one, say what changed, update the storyboard
(or the draft, in step 5), and send it back. Expect about three rounds. See
`references/notes.md` for how to turn vague notes ("looks cheap", "flat") into concrete
changes, and for links to reference videos (look at their frames with refs.py on a
downloaded copy only if the user provides the file or approves the download).

Every note that is a taste preference, not a one-off fix, gets added to the style file's
**Corrections** section right away (with today's date), so it is not lost if the session ends.

### 5. Build, check, draft (gate 3), learn

On "approved, edit it":

1. Say the plan and time for each heavy step, then run them one at a time:
   ```bash
   python3 .../matte.py edit/raw/trimmed.mp4 --out edit/layers --blur 18   # --blur 0 if no portrait blur
   ```
   (Refuses HDR input; re-makes matte.mp4 whenever trimmed.mp4 is newer than it.)
   Look at a few frames of `matte.mp4` (frames.py at ...) to confirm the person is white and
   the background black; if the matte misses the person (hands, hair, props), try
   `--quality accurate` or keep those shots uncut-out.
2. Build the HyperFrames composition in `edit/comp/` following `references/hyperframes-layers.md`
   and `hyperframes-core`. Use the style file's fonts, colours, caption rules and zoom habits.
   Lint (0 errors; the `nested_structure_needs_subcomposition` and `timeline_track_too_dense`
   warnings only affect Studio's timeline view and are fine here). Then check the layout with
   snapshots at the moment each graphic is fully in and mid-motion, before rendering:
   ```bash
   npx -y hyperframes snapshot . --at 0.2,5.6,9.5 --no-end --describe false -o ../qa/snap
   ```
   Always pass `--describe false`: otherwise, when GEMINI_API_KEY is set, it sends the frames
   to Gemini. Snapshots play the composition in the browser, NOT through the render path, so
   they cannot catch render-only problems (lost alpha, HDR). Then render to
   `edit/drafts/draft-NN.mp4` (commands in hyperframes-layers.md).
3. Check before sending:
   ```bash
   python3 .../qa.py edit/drafts/draft-NN.mp4 --out edit/qa
   ```
   Then **look** at `first.jpg`, `sheet.jpg` and stills (`frames.py at`) taken from the
   **rendered draft** at every graphic's start time. If the background is sharp when it should
   be blurred, or the graphics behind the speaker are missing, the cut-out lost its alpha:
   check `ffprobe ... color_transfer` on the layers (HDR?) and the render log for
   "HDR auto-promotion"; it must say "No HDR sources detected". Also check:
   the face is never covered, captions are readable and spelled right, no black edges,
   the first frame is the video itself (not black, not a title card unless the style says
   so), loudness near -14 LUFS. Fix and re-render anything that fails.
4. Send the draft with: what you checked, anything you know is still wrong, and the reminder
   that you cannot watch motion or hear the mix.
5. Notes → re-render (step 4 loop) until the user approves.
6. **Learn.** Write every correction from this video into the style file (Corrections,
   dated), promote repeated corrections into the main rules, and record the real render
   time. Tell the user in two or three lines what the next video will do differently.

## What this will not do

- Watch the video in motion or hear the sound mix: the final check is the user's.
- Make up likenesses of real people, or use unlicensed images, music or clips.
- Separate two people in frame: Mac person segmentation treats everyone as one mask.
- Do frame-perfect hair: the Vision mask is soft at the edges; busy backgrounds show it more.
