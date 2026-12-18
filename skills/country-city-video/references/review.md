# Reviewing the composed slides

Read `frames/overview.jpg` (all slides, 480 px each). For a slide you cannot judge at that size, open `frames/NN_base.png` and `frames/NN_txt.png`.

| Problem seen | Fix in plan.json | Then |
|---|---|---|
| Title or subtitle overlaps the subject | `layout: "band"` if it was `full`; otherwise pick a photo with more sky | `compose --only NN` |
| Subject cut off at the bottom (towers, cathedrals) | `gravity: "south"` or `"center"` | same |
| Mostly sky, subject tiny (fields, valleys) | `gravity: "center"` or `"south"` | same |
| Text hard to read on mid-tone sky | `text: "light"` (white with shadow) or `"dark"` | same |
| Streaks or smears in the sky band (busy top edge) | pick another photo, or `layout: "full"` if its top is already plain | same |
| Night slide: title on bright buildings | `layout: "fit"` (tall subject) or another crop | same |
| Wrong glyph or missing accent | set `plan.fonts` to a font that covers the script | full `compose` |
| Subtitle no longer matches the photo | edit `subtitle` | `compose --only NN` |

Stop after 3 rounds and report the remaining issues instead of looping.
