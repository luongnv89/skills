# Concept Board (Phase 2)

An idea described in words is hard to picture, so Phase 2 draws its concepts before
asking. The concept board is one HTML page that shows the drawn concept marks side by
side, 3 in the first round. The user picks one, and the pick fills the mark rows of the
decision sheet (`references/design-principles.md`). The invariant: no variant is
derived from a mark the user has not seen.

## When it runs

After the Phase 1 summary, before the decision sheet is confirmed. Run *Setup* in
`references/render-inspect.md` first: it detects the rasterizer, sets `CHROME`, creates
the preview directory and prints both paths. Shell variables may not survive between
commands, so write every later command with the printed absolute paths; `$preview`
below stands for that directory. With no product context, ask for it first (SKILL.md,
*Edge Cases*).

**Skip the board** only when the user supplies the mark (an SVG to keep) or asks to
skip it, and record the reason in the Phase 2 step report. A logo found in Phase 1 is
not a skip unless the user says to keep it. A supplied SVG takes the picked concept's
place: convert it to the Step 2 spec, read the mark rows from it, and confirm them with
the rest of the sheet. A skip with no supplied mark confirms the sheet in words.

**A brief that fixes the idea** ("two ledger lines inside a rounded frame") still gets
a board. The 3 concepts all follow the brief and differ in what it leaves open, such as
construction, stroke, radius or the layer split.

## Step 1: Draft 3 concepts

Each concept is a one-sentence idea plus its own values for the mark rows of the
decision sheet: mark type, construction, stroke, corner radius, layers and colours.
Concept 1 may be the brief's proposed `mark_idea`.

- The 3 differ in idea or construction; the same shape in another colour, radius or
  stroke is the same concept. Under a brief that fixes the idea, they differ in what
  the brief leaves open.
- Every rule for the canonical mark applies: the initial-only rule, fewest layers, the
  AI-default bans, `brief.bans`, the palette (detected colours, else the Default Style
  Guide), and 3:1 for the silhouette layer against the brand background
  (`references/svg-deliverables.md`).
- A symbol or lettermark concept is mark only, with no wordmark and no `<text>`: the
  wordmark font and casing are not confirmed yet. A wordmark-only concept skips Steps
  2 and 3; its card shows the name in the page font, captioned "rough wordmark", in
  place of the mark images.

## Step 2: Draw each concept

The main agent draws the concepts, since `svg-generator` refuses unconfirmed decisions.
Write `$preview/concept-1.svg`, `concept-2.svg` and `concept-3.svg` to `logo-mark.svg`'s
spec (`references/svg-deliverables.md`, *Step 1*): a `0 0 64 64` viewBox, `<path>`
elements, flat fills or strokes, no raster, no `<text>`, no filter or gradient. Never
write a concept to `/assets/logo/`, which holds only deliverables; nothing goes there
before the pick.

For each concept, also write the one-colour copies that `logo-black.svg` and
`logo-white.svg` will draw: `concept-N-black.svg` with every fill and stroke `#000000`,
and `concept-N-white.svg` with every fill and stroke `#FFFFFF`.

## Step 3: Run Gate 1 on each concept

Run Gate 1 steps 1–3 (`references/render-inspect.md`) on each concept before anyone
sees it, with the concept's idea in place of `brief.mark_idea`: render it at 16, 32, 64
and 512 px on the brand background, enlarge the small renders, look, and apply the
layer cut to the concept's own layer list. A layer the user asked for by name is cut
only after the user agrees. The mark the user picks is then the mark Phase 3 keeps.
With `magick`, join each concept's renders into a row (`+append`) and the rows into one
sheet (`-append`), and view the sheet.

Redraw or replace a concept that fails, is mistaken for an unrelated object (a hat, a
jar, a shredder), or loses its silhouette or merges two layers at 16 px. When the
failing part is one the user's brief fixed, keep it and note the problem on the
concept's card instead.

## Step 4: Build the board

Write `$preview/concept-board.html` (later rounds write `concept-board-r2.html` and up),
one self-contained page:

- One card per concept: its number and a short name; the mark at 160 px on the brand
  background; a row of it at 64, 32 and 16 px on the brand background; its one-colour
  copies at 64 px, black on `#FAFAFA` and white on `#0A0A0A`; the product name in the
  page font beside the mark at 48 px, captioned "rough lockup" (casing as the user gave
  it, else as the README writes it); the one-sentence idea; and its layers, colours,
  stroke and radius.
- Show each mark with `<img src="concept-N.svg">`, so the page shows the files the user
  picks from.
- Follow the showcase page rules (`references/brand-showcase.md`, items 1 and 4): a
  system font stack, flat cards with a 1px border, no shadow, gradient, hover lift,
  eyebrow label or remote font. Lay the cards out in up to 3 columns, and in 1 column
  below 900 px.
- Run the showcase's ban grep (`references/brand-showcase.md`, item 6) on the board and
  remove every hit.

With Chrome, screenshot the board and view it: one card per concept, no broken image,
no clipped mark. Raise the height if the cards run past the bottom.

```bash
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1440,1400 \
  --screenshot="$preview/board-1440.png" "file://$preview/concept-board.html"
```

## Step 5: Show it and ask

Open the round's board only where the user can see the window:

| Situation | Command |
|-----------|---------|
| macOS, `$SSH_CONNECTION` empty | `open "$preview/concept-board.html"` |
| Linux, `$DISPLAY` or `$WAYLAND_DISPLAY` set, `$SSH_CONNECTION` empty | `xdg-open "$preview/concept-board.html"` |
| Windows (Git Bash) | `start "" "$preview/concept-board.html"` |

Then print the board's absolute path as a `file://` URL. Over SSH or with no display,
skip the opener, say why, and print the paths of the board and of each concept's 512 px
render. Offer to serve the folder through an SSH tunnel:
`python3 -m http.server 8765 --bind 127.0.0.1 --directory "$preview"` on this machine,
then `ssh -L 8765:127.0.0.1:8765 <host>` on the user's. Record the server's process id;
*Clean-up* in `references/render-inspect.md` stops it.

Ask in one message, with a one-line summary of each concept:

- pick a concept by its number;
- combine two, naming the parts ("2's shape with 3's colours"); or
- reject them all and say what to change.

Ask every still-open decision in the same message, such as the wordmark font and
weight, and the casing when the user has not given it. The pick and these answers
confirm the decision sheet together.

## Step 6: Act on the answer

- **A pick:** write that concept's idea and values into the brief (`mark_idea` and
  `decisions`; `"confirmed": true` once every open decision is answered). Phase 3
  copies its `d=""` strings into `logo-mark.svg` unchanged, then runs Gate 1.
- **A combination:** ask which parts when the answer does not name them. Draw the
  combined mark as the next concept number, run Steps 2–5 on it as a new round, and ask
  again: the user has not seen it yet.
- **A rejection:** draw 3 new concepts from the feedback as a new round (Steps 1–5).
  After two rejected rounds, ask for a reference, such as a logo they like or a sketch,
  before drawing more.
- **No answer:** the run waits. A run the user ends here is `BLOCKED`
  (`references/final-report.md`).

If Gate 1 later redraws the mark, show the redraw on a one-card board and ask yes or no
before deriving variants. A no returns to Step 1.

## When something is missing

| Missing | What happens |
|---------|--------------|
| A rasterizer | Draw the concepts and build the board; the browser draws the SVGs. Step 3 checks geometry only (gaps in units, contrast by the formula, the layer cut by reasoning), and the step report says the concepts were not viewed |
| `magick` | View the small renders unenlarged, as Gate 1 does |
| Chrome | No board screenshot; the Step 3 renders are the check |
| A browser the user can see | Print the paths and offer the tunnel (Step 5) |

## Reporting

The Phase 2 step report's `Concept board` row names the concepts shown, the round and
the pick (`references/step-reports.md`). The Final Report's `Evidence:` line names the
board and the picked concept.
