# Home page

How `index.html`, `assets/showcase.js` and `assets/showcase.css` fit together, what you may change, and the brief for the look.

Contents: [Markup](#markup) · [Timing](#timing) · [How it plays](#how-it-plays) · [Layout](#layout) · [Look](#look)

## Markup

Start from `assets/home.html`. The player and both checks rely on these parts:

| Part | Rule |
|---|---|
| `<script src="assets/showcase.js">` | In `<head>`, with no `defer`, `async` or `type="module"`. Otherwise the finished story shows for a moment before it plays |
| `<main class="showcase" data-mode="log">` | `log` or `scenes`. Its only children are the `h1`, `.stage`, `.steps` and `.start` |
| `.stage-bar` with `.stage-label` | Where this happens, and the label from `surfaces.md` → *Stage label* |
| `.scene` with `id` and `data-beat` | Beats in order: `problem`, `start`, `use`, `solved`. For a second scene in a beat, repeat `data-beat` and use a new `id` |
| `.cue` | Appears on its turn, in document order. Never one cue inside another |
| `.typed` | Inside a cue, plain text only. Types itself |
| `data-until="<id>"` | On a passing state. The cue with that id, later in the same scene, replaces it |
| `.steps a` | Four links, each to the first scene of its beat |
| `.stage-control` and `.copy` | Keep `hidden` in the HTML: the player shows them, so nothing dead appears without it |
| `.start` | One action. With an install command, keep `.command` and at most one plain link. Without one, use only `<a class="button">` |

Write text as characters; escape only `&`, `<` and `>`. Text that a script adds later is invisible to visitors without JavaScript and to most crawlers, so the whole story stays in the HTML.

## Timing

All values are milliseconds.

- `data-wait` on a typed cue: the pause before the typing starts. Use 400 to 800.
- `data-wait` on any other cue: how long the product takes to answer. Use 200 to 900, and no value for lines that arrive together. Shorten real waits; do not make a slow product look instant when speed is the point of the story.
- `data-hold` on a cue: how long it stays alone before the next cue. Give one to every message or passing state people must read, 1500 or more.
- `data-hold` on a scene: how long it stays after its last cue. The default is 1600. Give a scene with a sentence to read 2500 or more, about 250 ms for each word that is new.
- Give the failure in `problem` a longer hold than anything else. If visitors miss it, the rest means nothing.

## How it plays

It starts by itself, once. It stops on the solved state and offers Replay; it never loops. Pause is always visible while it plays, because anything that moves for more than five seconds must be stoppable. A step link jumps to its beat and plays on. A link to `index.html#step-3` opens at that beat.

With reduced motion it opens on the finished story and each step shows its beat in its final state. Without JavaScript every scene is visible, top to bottom.

Do not edit `showcase.js` for one site. If a story needs more than cues, typing and passing states, simplify the story.

## Layout

- From 960px wide: the stage fills one side, and headline, steps and action fill the other, all within one screen, also at 1280x720.
- On a phone: headline, stage, steps, action. The stage starts in the upper half of the first screen. Tapping a step scrolls the stage back into view.
- Keep every rule marked `keep` in `showcase.css`. They prevent a wide page, a jumping page and a flash of the finished story.
- Navigation: four or five links in the header, legal pages in the footer. Same window, no `target="_blank"` for the site's own pages.

## Look

The bundled look is neutral and complete. With `frontend-design` loaded, give it the built site and this brief. An item here wins over that skill's own rule:

- **Pre-authorized.** Just build it: state the direction in one line and ask nothing. Leave this out when the user asked to review the design.
- **Style source.** The user's brand notes, then the project's design-rules file (`DESIGN.md`, `docs/DESIGN.md` or a *Design* section in `AGENTS.md` or `CLAUDE.md`) and its token values, then the product's own interface. Copy values; never link the project's stylesheets.
- **What to change:** the tokens, the surface classes and the page typography in `showcase.css`, and page-specific classes inside scenes.
- **What to keep:** the page structure, every word, every `data-` attribute and hook class in *Markup*, every rule marked `keep`, and `showcase.js`.
- **Motion on load is wanted.** The story plays when the page opens. It has a pause control and a reduced-motion state. Add no other motion.
- **Nothing added:** no hero, badge, icon, illustration, gradient, statistic or testimonial.
- **The stage is the picture.** It gets the space and the contrast; everything around it stays quiet.
- **An app on the stage looks like the app**, not like the site.
- **Skip** repo sync and the project's own build and tests. Return the check results instead of a separate final report.

Run both checks again after the look changes: styling can break the layout rules.
