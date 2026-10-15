# Layer stack for a talking-head edit in HyperFrames

HyperFrames (HeyGen, open source) renders an HTML composition to MP4 with headless Chrome +
FFmpeg. For exact syntax, attribute names, GSAP wiring, lint and render flags, follow the
`hyperframes-core` and `hyperframes-cli` skills; they win over this file.

Basics (tested with CLI 0.8.159): a composition root carries `data-composition-id`,
`data-start`, `data-duration`, `data-width`, `data-height`; timed elements use `class="clip"`
with `data-start`, `data-duration`, `data-track-index`; `<video>`/`<audio>` use the same timing
and `data-volume`; animation is a paused GSAP timeline registered on
`window.__timelines["<composition id>"]`.

## Commands (tested)

```bash
export HYPERFRAMES_SKIP_SKILLS=1          # stop init from installing every HyperFrames skill
cd edit && npx -y hyperframes init comp --non-interactive --example blank \
  --resolution portrait --skip-transcribe
cd comp && npx -y hyperframes lint .      # must say 0 errors
nice -n 15 npx -y hyperframes render . -o ../drafts/draft-01.mp4 -q draft -w 2   # drafts
nice -n 15 npx -y hyperframes render . -o ../final.mp4 -q delivery -w 2         # final
```

Without `--video`, the blank example has an empty root: put every layer inside the
`<div ... data-composition-id="main">` element. (With `--video` it copies the clip in as
`clip.mp4` and adds it as an a-roll with sound; remove that when the layers below replace it.)
`-w 2` keeps it to two Chrome workers so the machine stays cool. `--skip-transcribe` because
the transcript comes from this skill's `transcribe.py`. `hyperframes doctor` reporting Docker,
whisper-cpp, Kokoro or MusicGen missing is fine; none are needed here.

## Stack (bottom to top)

| z-index | Element | Source |
|---|---|---|
| 0 | background video | `edit/layers/background.mp4` (blurred) or `edit/raw/trimmed.mp4` |
| 1 | graphics that sit **behind** the speaker | HTML/CSS/GSAP, Lottie, Three.js |
| 2 | the speaker cut-out | `edit/layers/cutout.webm` (VP9 with alpha) |
| 3 | captions and graphics **in front** | `captions.html` + HTML/CSS/GSAP |
| audio | voice | `voice.wav` from `voice.py` (stereo, at the loudness target) |
| audio | SFX, music | `sfx/`, `music/`; music well under the voice (`hyperframes-audio` for ducking) |

Front/back order comes from CSS `z-index`, **not** from `data-track-index` (that is only a
Studio lane). Give each layer group a wrapper with an explicit z-index.

**Silence the videos with `data-volume="0"`.** The HTML `muted` attribute alone does not stop
the renderer mixing a video's sound in. Every `<video>` gets `muted data-volume="0"`, and the
only voice is the `<audio id="voice" src="voice.wav" data-volume="1">` from `voice.py`.
`voice.py` writes stereo on purpose: the render is stereo, and a mono voice measured at -14 LUFS
comes out at -11 once it is copied to both channels (tested).

Copy the layer files and `voice.wav` into the comp folder and reference them by relative path.
Tested: a VP9-alpha `cutout.webm` at a higher z-index composites correctly over the background
video, with the transparent area showing the graphics beneath.

## Rules

- Background and cut-out must stay frame-locked: same start, same duration, same zoom. A single
  wrapper around both videos would trap the behind-graphics outside it (a transformed wrapper
  is its own stacking context), so use **two identical wrappers** and always tween them together:
  ```html
  <div id="camBg" class="cam" style="z-index:0"><video id="bg" class="clip" src="background.mp4" muted data-volume="0" ...></video></div>
  <div id="behind" style="position:absolute;inset:0;z-index:1"> ...graphics behind the speaker... </div>
  <div id="camFg" class="cam" style="z-index:2"><video id="cutout" class="clip" src="cutout.webm" muted data-volume="0" ...></video></div>
  <div id="front" style="position:absolute;inset:0;z-index:3"> ...captions, name cards... </div>
  ```
  `.cam { position:absolute; inset:0; transform-origin: 50% 32%; }` (origin near the face), and
  `tl.to(["#camBg", "#camFg"], { scale: 1.15, duration: 0.12, ease: "power2.out" }, t)`.
  The wrappers carry no `data-start` (a timed ancestor of a timed `<video>` is a lint error).
- **All layers must be SDR.** HDR-tagged media (iPhone HLG) switches the render to the HDR
  path, which drops the cut-out's alpha and is ~6x slower. The render log must say
  "No HDR sources detected, rendering SDR". See SKILL.md step 2.0 (`to_sdr.py`).
- If a section needs no behind-graphics, the cut-out can be skipped there; with no blur, the
  background video alone is the speaker.
- Captions: from `captions.py` (timings from the trimmed clip's `words.json`). Never retype
  captions by hand. Paste `captions.html` into `#front` and `captions.js` before the timeline
  is registered; style `.cap`, `.cap-in` and `.k` from the style file.
- Keep graphics out of the face. Get the face box from stills (`frames.py at`) and keep a
  safe zone; check it again in qa.
- Platform safe zones for 9:16: keep text out of the top ~12% and bottom ~20% (UI overlays).
  At 1080x1920 that is y 230-1536. The ceiling space above the head is usually ~12-23%.
- First frame is the video: no fade from black at t=0.
- Render at the source size and fps of trimmed.mp4. Render one short section first to
  measure speed, tell the user the estimate, then render the whole thing.

## Graphics that come out from behind the speaker (tested)

The cut-out sits in front of the behind layer, so a graphic is hidden wherever it overlaps the
person. To make it emerge from behind the head:

- Put it in `#behind`. Its start state is offset onto the face (head centre is roughly
  x 540, y 650-750 in a centred waist-up 1080x1920 shot; measure from the stills) and scaled
  so it is narrower than the head (~400 px wide at the eyes), e.g. a card whose resting
  centre is (845, 334): `fromTo(el, {x: -305, y: 380, scale: 0.6}, {x: 0, y: 0, scale: 1,
  duration: 0.5, ease: "back.out(1.4)"})`. Rows of cards: same `y`, each card's `x` offset to
  the centre, stagger ~0.08 s. Exits can reverse the move (slide back behind the head).
- Graphics resting **beside** the head at face height (a CTA chip at y ~600) can slide out
  sideways: `fromTo(el, {x: -410}, {x: 0, ...})`. Arms and hands will also pass in front of
  them; that is correct, but keep them clear of the gesture zone where possible.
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
