# Taking notes like an editor

Users give notes in plain words. Turn each into a concrete change, apply it, and say what
you changed in one line. Real notes from the tutorial this skill is based on, with how to act:

| Note | Concrete change |
|---|---|
| "The colours look like Claude's brand. Use mine: white and my yellow, so it stands out on my green wall." | Replace palette with the user's hex values; check contrast against the wall colour in the stills; add to style file. |
| "These cards look flat, like they were slapped on. Give them depth and a shadow, and show video playing in them, not text." | Add perspective tilt + soft drop shadow + slight scale-in; put a muted video clip inside the card instead of text. |
| "Blur my background a little so I stand out, like portrait mode." | `matte.py --blur 12-20` and use background.mp4 + cutout.webm. |
| "The film strips don't look nice. Show the frames another way. And what is the avocado doing? Give him a job." | Drop the element type; propose 2 alternatives in the storyboard; give every mascot/object an action tied to the line being said. |
| "Take the type style from this video: [link]. Use it in one or two places, don't overdo it." | Look at frames of that video (ask before downloading); match weight/case/spacing; use it on max 2 rows and mark them. |
| "Cut the part from 'it's crazy that' to 'everything is possible' and join the ending straight after." | Find both phrases in words.json, remove that span in keep.json, re-cut from the original, re-read back. |

## Habits

- Vague note ("looks cheap") → name the likely cause (flat colour, no depth, default font,
  too many elements) and propose a fix; do not ask the user to diagnose it.
- If a note conflicts with an earlier rule, ask which wins, then update the style file.
- Keep a short changelog per round at the top of storyboard.md so the user sees what moved.
- Taste notes go into the style file's Corrections immediately, dated.
