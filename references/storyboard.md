# Storyboard format

One row per transcript line. The point is that the user can approve the edit without
watching anything, so each row must show *what will be on screen*, not describe it vaguely.

## storyboard.md (for reading and diffing between rounds)

```
## 03  [4.10-6.85]  "put your clip in one folder"
still: stills/03.jpg
frame: 115% punch-in. Caption lower third: "ONE FOLDER" (FOLDER in brand yellow).
       Behind me, a 3D folder icon drops into the empty space top-right, files fly in.
sfx:   soft whoosh on the drop (sfx/whoosh_02.wav)
why:   the line is the key instruction; the folder makes it concrete
```

## storyboard.html (what the user approves)

A single self-contained page, opened with `open`. For each row:

- the real still (`stills/NN.jpg`) in a 9:16 box, with the planned frame mocked on top in
  HTML/CSS: zoom shown by scaling the still inside the box, the caption with the exact words
  in the style's font feel, size, colour and position, boxes or icons where graphics go,
  labelled if they are 3D or video,
- beside it: time range, the exact line, the visual in one sentence, the sound effect.

Use the style file's colours and fonts (Google Fonts are fine) so the mock looks like the
user's videos, not like a generic template. Number the rows so notes can say "row 7".

Rows are beats, not just transcript lines: split a long line where something changes on
screen (a zoom, a graphic entering), and pull those stills with `frames.py at`.

Place things where they can live in the final video: words only between y 168 and 1330 of
1080x1920 (platform UI covers the top and everything below; see hyperframes-layers.md),
captions above where the hands move (look at the stills), and graphics in the empty space
around the speaker. Label anything that sits behind the speaker ("behind head")
and say in the row how it enters (e.g. "rises from behind the head").

Before sending, check every row: do the caption words equal the words said in that line?
Does any graphic cover the face in the still? Is anything invented that needs real footage
(a real person, a logo, a product screenshot)? List those needs at the top of the page.
