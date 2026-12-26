# Story, timing and layout

## Shape

One film carries one thought. For a product, five beats work at 15 to 35 s:

1. **Pain** (0 to 3 s): the problem, happening. Readable on frame 0, without sound. Never open on the logo.
2. **Turn** (one hit): the product arrives as an object that acts on the problem. This is the shot worth path tracing.
3. **Proof** (2 to 4 shots): the real screen or command, one idea each.
4. **Promise** (up to 3 short lines): what it does not do, or what it costs.
5. **End card**: the object again, at rest; name, one line, link. Hold it for at least 3 s.

**Under 10 s**, keep three beats: pain (1 to 2 s), turn (the hit at about the middle), end card (at least 2 s with everything on it). Drop proof and promise. Name, line and link can arrive within 1 s of the hit. A 5 s reveal fits in one traced shot: hook from 0, gone by 1250; the part sets off at about 1250; hit at 2500; name by 2700; hold to 5000.

**Pick the object from the subject.** Ask what the product moves, stops, holds, sorts or joins, and make that thing solid: cards that fall into a row for a file sorter, a stamp for approval, a stack for backups. A shape that would suit any product is the wrong shape.

**Use the logo's own geometry.** The strongest motif is a part of the mark that can move: a block, a dot, a gap. Let it do the job in the turn, mark things in the proof shots, and land home on the end card.

**Let 3D mean something.** Weight, contact, light, depth and liquid earn path tracing. A page of text does not: keep reading shots `flat`.

## Storyboard table

| Start ms | Shot | Kind | What moves | Words on screen | Sound | Source of the claim |
|---|---|---|---|---|---|---|
| 0 | leak | 3d | the terminal turns, runs start at the key | Your agent just printed your API key. | low pulse, drips | docs: threat model |

## Timing

- 120 BPM: a beat is 500 ms, a bar 2 s. Start shots and place hits on beats.
- The contact, its sound and its light share one time constant.
- Words stay readable, after they settle, for at least `max(0.6 s, words / 3.5)`. Too long for the shot? Cut words, not time.
- One eye target at a time. Bring in the next one when the last has settled.
- Leave 1 to 2 s after a big hit. Fill it with a ringing tail, not silence.

## Honest claims

- Write the claim, then its source. No source, no claim.
- Carry limits over: if the docs say a feature catches accidental leaks only, the film must not say "never leaks".
- Don't show a download link, price, rating or platform that does not exist yet.

## Landscape

960 × 540 points (1920 × 1080 px). Side margins 64 points. Headlines 46 to 60 pt, support lines 24 to 27 pt, terminal text 17 pt or more.

## Vertical

540 × 960 points (1080 × 1920 px). A new layout, not a crop.

- Keep copy in x 60 to 480 and y 135 to 620. Below y 420, keep it left of x 390: app buttons sit there. The end card may be centred when it is the last thing on screen.
- Split headlines into 2 or 3 short lines, each its own `headline` call with its own key, 1.25 × the type size apart. The template's hook has room for 3 lines of 40 pt above the card.
- Terminal text 19 pt. Break long commands with a real `\` continuation and run the broken form too.
- Capture app windows narrow, or show one part of the screen large.
- Objects can grow about 15%. The camera distance is longer (`DIST` 16).
- Keep every `T_` time equal to the landscape film, so both share one soundtrack.

App button positions change. If the user has a current safe-area guide, use theirs.
