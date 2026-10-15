# Taking notes like an editor

Users give notes in plain words. Turn each into a concrete change, apply it, and say what
you changed in one line. Typical notes and how to act on them:

| Kind of note | Concrete change |
|---|---|
| The colours feel like someone else's brand; use mine | Replace the palette with the user's hex values; check contrast against their background (wall colour) in the stills; add to the style file. |
| Cards look flat or pasted on | Add depth: slight perspective tilt, soft drop shadow, a short scale-in; show real footage or a screenshot playing inside the card instead of text. |
| Make me stand out from the background | `matte.py --blur 12-20` and use background.mp4 + cutout.webm (portrait-mode look). |
| An element looks cheap, or an object or mascot has no purpose | Drop that element type and propose two alternatives in the storyboard; give every object an action tied to the words being said. |
| Use the type style from this reference video, sparingly | Look at frames of that video (ask before downloading it); match weight, case and spacing; use it in at most two rows and mark them. |
| Remove the part from one phrase to another | Find both phrases in words.json, remove that span from keep.json, re-cut from the original, read it back. |

## Habits

- Vague note ("looks cheap") → name the likely cause (flat colour, no depth, default font,
  too many elements) and propose a fix; do not ask the user to diagnose it.
- If a note conflicts with an earlier rule, ask which wins, then update the style file.
- Keep a short changelog per round at the top of storyboard.md so the user sees what moved.
- Taste notes go into the style file's Corrections immediately, dated.
