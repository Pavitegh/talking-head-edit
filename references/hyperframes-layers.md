# Layer stack for a talking-head edit in HyperFrames

HyperFrames (HeyGen, open source) renders an HTML composition to MP4 with headless Chrome +
FFmpeg. For exact syntax, attribute names, GSAP wiring, lint and render flags, follow the
`hyperframes-core` and `hyperframes-cli` skills; they win over this file.

Basics (tested on this Mac 2026-10-14, CLI 0.8.159): a composition root carries
`data-composition-id`, `data-start`, `data-duration`, `data-width`, `data-height`; timed
elements use `class="clip"` with `data-start`, `data-duration`, `data-track-index`;
`<video>`/`<audio>` use the same timing and `data-volume`; animation is a paused GSAP
timeline registered on `window.__timelines["<composition id>"]`.

## Commands (tested)

```bash
export HYPERFRAMES_SKIP_SKILLS=1          # stop init from installing every skill
cd edit && npx -y hyperframes init comp --non-interactive --example blank \
  --resolution portrait --video ../edit/raw/trimmed.mp4 --skip-transcribe
cd comp && npx -y hyperframes lint .      # must say 0 errors
nice -n 15 npx -y hyperframes render . -o ../drafts/draft-01.mp4 -q draft -w 2   # drafts
nice -n 15 npx -y hyperframes render . -o ../final.mp4 -q delivery -w 2         # final
```

`init --video` copies the clip in as `clip.mp4` (H.264) and adds it as the a-roll on track 0
with its audio. `-w 2` keeps it to two Chrome workers so the Mac stays cool (default is auto).
`--skip-transcribe` because transcripts come from this skill's mlx-whisper, not whisper-cpp.
`hyperframes doctor` reporting Docker, whisper-cpp, Kokoro or MusicGen missing is fine;
none are needed here.

## Stack (bottom to top)

| Track | Element | Source |
|---|---|---|
| 0 | background video (muted) | `edit/layers/background.mp4` (blurred) or `edit/raw/trimmed.mp4` |
| 1 | graphics that sit **behind** the speaker | HTML/CSS/GSAP, Lottie, Three.js |
| 2 | the speaker cut-out (muted) | `edit/layers/cutout.webm` (VP9 with alpha) |
| 3 | captions and graphics **in front** | HTML/CSS/GSAP |
| audio | voice | audio of `edit/raw/trimmed.mp4` (or synced.wav cut the same way) |
| audio | SFX, music | `sfx/`, `music/`; music ducked well under the voice |

Front/back order comes from CSS `z-index`, **not** from `data-track-index` (that is only a
Studio lane). Give each layer group a wrapper with an explicit z-index.

Copy the layer files into the comp folder and reference them by relative path. Remove the
`clip.mp4`/`trimmed.mp4` a-roll that `init --video` added when the layers replace it. Tested: a
VP9-alpha `cutout.webm` as a `muted` `<video class="clip">` on a higher track composites
correctly over the track-0 video, with the transparent area showing what is beneath.
When `background.mp4` replaces the a-roll, keep the voice on one element only (mute the
other) so the audio is not doubled.

## Rules

- Tracks 0 and 2 must stay frame-locked: same start, same duration, same zoom. A single
  wrapper around both videos would trap the track-1 graphics outside it (a transformed
  wrapper is its own stacking context), so use **two identical wrappers** and always tween
  them together (tested 2026-10-14):
  ```html
  <div id="camBg" class="cam" style="z-index:0"><video id="bg" class="clip" src="background.mp4" muted ...></video></div>
  <div id="behind" style="position:absolute;inset:0;z-index:1"> ...graphics behind the speaker... </div>
  <div id="camFg" class="cam" style="z-index:2"><video id="cutout" class="clip" src="cutout.webm" muted ...></video></div>
  <div id="front" style="position:absolute;inset:0;z-index:3"> ...captions, name cards... </div>
  ```
  `.cam { position:absolute; inset:0; transform-origin: 50% 32%; }` (origin near the face), and
  `tl.to(["#camBg", "#camFg"], { scale: 1.15, duration: 0.12, ease: "power2.out" }, t)`.
  The wrappers carry no `data-start` (a timed ancestor of a timed `<video>` is a lint error).
- **All layers must be SDR.** HDR-tagged media (iPhone HLG) switches the render to the HDR
  path, which drops the cut-out's alpha and is ~6x slower. The render log must say
  "No HDR sources detected, rendering SDR". See SKILL.md step 2.0 (`to_sdr.py`).
- If the speaker should simply be on top with no "behind" graphics in a section, track 2 can
  be skipped there; with no blur, track 0 alone is the speaker.
- Captions: words and timings come from `edit/storyboard/words.json` (transcript of the
  trimmed clip). Never retype captions by hand.
- Keep graphics out of the face. Get the face box from stills (frames.py at) and keep a
  safe zone; check it again in qa.
- Platform safe zones for 9:16: keep text out of the top ~12% and bottom ~20% (UI overlays).
  At 1080x1920 that is y 230-1536. The ceiling space above the head is usually ~12-23%.
- First frame is the video: no fade from black at t=0.
- Render at the source size and fps of trimmed.mp4. Render one short section first to
  measure speed, tell the user the estimate, then render the whole thing.

## Graphics that come out from behind the speaker (tested 2026-10-14)

The cut-out sits in front of track 1, so a graphic is hidden wherever it overlaps the person.
To make it emerge from behind the head:

- Put it in `#behind`. Its start state is offset onto the face (head centre is roughly
  x 540, y 650-750 in a centred waist-up 1080x1920 shot; measure from the stills) and scaled
  so it is narrower than the head (~400 px wide at the eyes), e.g. a card whose resting
  centre is (845, 334): `fromTo(el, {x: -305, y: 380, scale: 0.6}, {x: 0, y: 0, scale: 1,
  duration: 0.5, ease: "back.out(1.4)"})`. Rows of cards: same `y`, each card's `x` offset to
  the centre, stagger ~0.08 s. Exits can reverse the move (slide back behind the head).
- Graphics resting **beside** the head at face height (a CTA chip at y ~600) can slide out
  sideways: `fromTo(el, {x: -410}, {x: 0, ...})`. Note arms and hands will also pass in
  front of them; that is correct, but keep them clear of the gesture zone where possible.
- A headline can rise from behind the head at t=0 (`fromTo(hl, {y: 430}, {y: 0, duration:
  0.75, ease: "power3.out"})`): the first frame then shows it partly hidden by the head.
- Don't let two behind-head graphics cross: finish one's exit before the next one's entry.
- Check with `hyperframes snapshot --at` mid-motion (the head should visibly cut through the
  graphic), then confirm in stills from the **render** (snapshots skip the render path).
- Captions, name cards, anything that must stay readable: keep them in `#front`.

## Fonts

A named `font-family` needs either an in-file `@font-face` to a local file or a Google Fonts
`<link href="https://fonts.googleapis.com/css2?family=...">` in the head; lint accepts both
(`font_family_without_font_face` otherwise). Montserrat 900 via Google Fonts worked.

## Voice level

Bring the voice to about -14 LUFS before it goes in: extract it to `voice.wav` and use one
`<audio id="voice">` (mute both videos). One-pass `loudnorm` undershot (-15.2 LUFS from
-18.6); fixed gain plus a limiter landed on target:
```bash
ffmpeg -i trimmed.mp4 -vn -af "volume=<target - measured>dB,alimiter=limit=0.84:level=false" \
  -ar 48000 -c:a pcm_s16le comp/voice.wav     # measure first: -af ebur128=peak=true -f null -
```
