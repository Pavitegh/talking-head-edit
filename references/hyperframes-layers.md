# Layer stack for a talking-head edit in HyperFrames

HyperFrames (HeyGen, open source) renders an HTML composition to MP4 with headless Chrome +
FFmpeg. For exact syntax, attribute names, GSAP wiring, check and render flags, follow the
`hyperframes` and `hyperframes-cli` skills; they win over this file.

Basics (tested with CLI 0.8.200): `index.html` is the root composition. Its root carries
`data-composition-id="main"`, `data-start`, `data-duration`, `data-width`, `data-height` and
holds only media, the camera wrappers and scene hosts. Captions and graphics live in scene files
under `compositions/`, each mounted by a host `<div>` with `data-composition-src`. Timed
elements use `class="clip"` with `data-start`, `data-duration`, `data-track-index`; animation
is a paused GSAP timeline registered as `window.__timelines["<composition id>"]`, one per file.
Media and fonts go in `assets/` and are referenced root-relative (`assets/cutout.webm`), in
scene files too.

## Commands (tested)

```bash
export HYPERFRAMES_SKIP_SKILLS=1          # stop init from installing HyperFrames skills
cd edit && npx -y hyperframes init comp --non-interactive --resolution portrait --skip-transcribe
cd comp && npx -y hyperframes lint .      # quick feedback while writing
npx -y hyperframes check --json           # the gate: lint, runtime, layout, contrast; 0 errors
nice -n 15 npx -y hyperframes render . -o ../drafts/draft-01.mp4 --quality draft --workers 2   # drafts
nice -n 15 npx -y hyperframes render . -o ../final.mp4 --quality delivery --workers 2         # final
npx -y hyperframes preview --background   # Studio preview for the user; preview --stop after
```

`init` makes a blank project (`index.html` with a placeholder title, `package.json` pinning the
CLI version): replace `index.html` with the stack below, and delete the `AGENTS.md` and
`CLAUDE.md` it writes: they send the agent into HyperFrames' own film workflow, while this skill
drives the order of work (the HyperFrames skills still rule on syntax). `--workers 2` keeps it
to two Chrome workers so the machine stays cool. `--skip-transcribe` because the transcript
comes from this skill's
`transcribe.py`. `hyperframes doctor` reporting Docker, whisper, Kokoro or MusicGen missing is
fine; none are needed here.

## Stack (bottom to top)

| z-index | Element | Source |
|---|---|---|
| 0 | background video, in wrapper `#camBg` | `assets/background.mp4` (blurred) or `assets/trimmed.mp4` |
| 1 | scenes that sit **behind** the speaker | `compositions/<beat>.html`, host `data-track-kind="graphics"` |
| 2 | the speaker cut-out, in wrapper `#camFg` | `assets/cutout.webm` (VP9 with alpha) |
| 3 | scenes **in front** (name cards, CTA) | `compositions/<beat>.html`, host `data-track-kind="graphics"` |
| 4 | captions | `compositions/captions.html` from `captions.py`, host `data-track-kind="captions"` |
| audio | voice | `assets/voice.wav` from `voice.py` (stereo, at the loudness target) |
| audio | SFX, music | `sfx/`, `music/` copied into `assets/`; music well under the voice (`media-use` mixing.md for ducking) |

Front/back order comes from CSS `z-index` on the hosts and wrappers, **not** from
`data-track-index` (that is only a Studio lane).

**Silence the videos with `muted`.** The voice is the only sound: every `<video>` gets `muted`
(tested on 0.8.200: a muted video with a loud tone rendered silent, so the old
`data-volume="0"` workaround is no longer needed), and the one
`<audio id="voice" class="clip" src="assets/voice.wav" data-volume="1">` comes from `voice.py`.
`voice.py` writes stereo on purpose: the render is stereo, and a mono voice measured at -14 LUFS
comes out at -11 once it is copied to both channels (stereo -14 in measured -14 out, 0.8.200).

Copy the layer files and `voice.wav` into `comp/assets/`. Tested: a VP9-alpha `cutout.webm` at
a higher z-index composites correctly over the background video in the render, with the
transparent area showing the behind scene beneath.

## index.html (tested shape)

```html
<style>
  #root { position: relative; width: 100%; height: 100%; overflow: hidden; }
  .cam { position: absolute; inset: 0; transform-origin: 50% 32%; }   /* origin near the face */
  .cam video { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; }
</style>
<div id="root" data-composition-id="main" data-start="0" data-duration="13.5" data-width="1080" data-height="1920">
  <div id="camBg" class="cam" style="z-index:0"><video id="bg" class="clip" src="assets/background.mp4" muted playsinline data-start="0" data-duration="13.5" data-track-index="0"></video></div>
  <div id="hook" data-composition-id="hook" data-composition-src="compositions/hook.html" data-start="0" data-duration="3" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index:1"></div>
  <div id="camFg" class="cam" style="z-index:2"><video id="cutout" class="clip" src="assets/cutout.webm" muted playsinline data-start="0" data-duration="13.5" data-track-index="2"></video></div>
  <div id="cta" data-composition-id="cta" data-composition-src="compositions/cta.html" data-start="10" data-duration="3.5" data-track-index="3" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index:3"></div>
  <!-- captions host: the line captions.py prints -->
  <audio id="voice" class="clip" src="assets/voice.wav" data-start="0" data-duration="13.5" data-track-index="6" data-volume="1"></audio>
</div>
<script>
  const tl = gsap.timeline({ paused: true });
  tl.to(["#camBg", "#camFg"], { scale: 1.15, duration: 0.12, ease: "power2.out" }, 2.0);   // punch-in
  window.__timelines["main"] = tl;
</script>
```

A scene file puts everything inside `<template>`, styles its root as `#root` (transparent, no
background, or it hides the speaker), and registers its own timeline under the same id as its
host and `data-composition-id` (a mismatch makes each render wait 45 s per scene):

```html
<template>
  <style> #root { position: absolute; inset: 0; } #hook-hl { position: absolute; ... } </style>
  <div id="root" data-composition-id="hook" data-width="1080" data-height="1920">
    <div id="hook-hl" class="clip" data-start="0" data-duration="3" data-track-index="0"><div id="hook-hl-in">...</div></div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#hook-hl-in", { y: 430 }, { y: 0, duration: 0.75, ease: "power3.out" }, 0);
    window.__timelines["hook"] = tl;
  </script>
</template>
```

## Rules

- One scene per graphic beat (hook headline, workflow cards, CTA), so the user sees each as its
  own block in Studio and can move or trim it. Prefix ids with the scene name (`#hook-hl`): ids
  must be unique across the assembled page. Use `fromTo`, not `from`, inside a scene.
- Animate a child of a `.clip` (`#hook-hl-in`), never the clip itself, and never put a CSS
  `transform` on an element GSAP transforms.
- Background and cut-out must stay frame-locked: same start, same duration, same zoom. A single
  wrapper around both videos would trap the behind-scenes outside it (a transformed wrapper is
  its own stacking context), so use **two identical wrappers** and always tween them together,
  as above. The wrappers carry no `data-start` (time a `<video>` or its wrapper, never both).
- **All layers must be SDR.** HDR-tagged media (iPhone HLG) switches the render to the HDR
  path, which drops the cut-out's alpha and is ~6x slower. The render log must say
  "No HDR sources detected, rendering SDR". See SKILL.md step 2.0 (`to_sdr.py`). Blur and
  grades stay baked into the layer files by `matte.py`; HyperFrames forbids CSS filters on
  footage.
- If a section needs no behind-graphics, the cut-out can be skipped there; with no blur, the
  background video alone is the speaker.
- Captions: from `captions.py` (timings from the trimmed clip's `words.json`). Never retype
  captions by hand. Mount its scene with the host line it prints, set that host's
  `data-duration` to the root's, and style `.cap`, `.cap-in` and `.k` in the scene's `<style>`
  from the style file. Bundled fonts resolve by name (Montserrat, Inter, Poppins, Oswald,
  Outfit, Archivo Black, League Gothic and more; `hyperframes` format.md has the list); any
  other family needs `@font-face` to a file in `assets/fonts/` or lint fails.
- Keep graphics out of the face. Get the face box from stills (`frames.py at`) and keep a
  safe zone; check it again in qa.
- Platform safe zones for 9:16 (HyperFrames `types/vertical.md`): at 1080x1920 every word sits
  between y 168 and 1330, nothing readable under the right-hand action rail; below 1330 only
  texture. Captions sit at the bottom of that band (the captions.py default puts their bottom
  edge at y 1300). The ceiling space above the head is usually ~12-23%.
- `check` contrast-tests captions over the footage. Over bright or busy footage fix a failure
  with a stronger shadow or a scrim sized to the text (30-40%), never a full-width bar.
- First frame is the video: no fade from black at t=0.
- Render at the source size and fps of trimmed.mp4. Render one short section first to
  measure speed, tell the user the estimate, then render the whole thing.

## Graphics that come out from behind the speaker (tested)

The cut-out sits in front of the behind scenes, so a graphic is hidden wherever it overlaps the
person. To make it emerge from behind the head:

- Put it in a scene at z-index 1. Its start state is offset onto the face (head centre is
  roughly x 540, y 650-750 in a centred waist-up 1080x1920 shot; measure from the stills) and
  scaled so it is narrower than the head (~400 px wide at the eyes), e.g. a card whose resting
  centre is (845, 334): `fromTo(el, {x: -305, y: 380, scale: 0.6}, {x: 0, y: 0, scale: 1,
  duration: 0.5, ease: "back.out(1.4)"})`. Rows of cards: same `y`, each card's `x` offset to
  the centre, stagger ~0.08 s. Exits can reverse the move (slide back behind the head).
- Graphics resting **beside** the head at face height (a CTA chip at y ~600) can slide out
  sideways: `fromTo(el, {x: -410}, {x: 0, ...})`. Arms and hands will also pass in front of
  them; that is correct, but keep them clear of the gesture zone where possible.
- A headline can rise from behind the head at t=0 (`fromTo(hl, {y: 430}, {y: 0, duration:
  0.75, ease: "power3.out"})`): the first frame then shows it partly hidden by the head.
- Where it **rests**, text behind the head reads best 30-55% covered. `check` reads the
  cut-out's alpha: a word held 80% behind the speaker, or two neighbouring words each half
  behind, is a `text_occluded` error (a moment mid-entrance is only info). Move or resize the
  graphic; if the user wants it buried on purpose, put `data-layout-allow-occlusion` on the
  **text element** itself (tested: on the cut-out `<video>` it does nothing).
- Don't let two behind-head graphics cross: finish one's exit before the next one's entry.
- Check with `hyperframes snapshot --at` mid-motion (the head should visibly cut through the
  graphic), then confirm in stills from the **render** (snapshots skip the render path).
- Captions, name cards, anything that must stay readable: keep them in front (z-index 3-4).
