# Inside a product repo

Most runs start inside the product's own repository. The repo holds material no web page shows: store text and the screenshot kit behind it, the page's source, brand tokens, the release state, and earlier marketing runs. Read this file in Step 1 when `context` finds a repo, and use it through Step 5.

## Run `context` first (Step 1)

`python3 <skill>/scripts/mvideo.py context` (current folder) or `context <repo>`. It is read-only, makes no network call, and returns JSON:

| Key | What it lists | Used in |
|---|---|---|
| `repo`, `git` | the repo root; `repo: null` plus a `note` when the folder is not a repo | all |
| `project_base` | `<root>/marketing-video`: the project folder goes in `<project_base>/<slug>/` | Step 1 |
| `agent_rules` | `AGENTS.md`, `CLAUDE.md` and similar | Step 1 |
| `store_text` | store-listing folders per locale (fastlane `metadata/<locale>/name.txt` …) | Step 2 |
| `screenshots` | image folders with counts; `possibly_mockup` when SVG or "mock" | Steps 2, 5 |
| `page_source` | the landing page's source files (`index.html`, `website/`, `landing.html` …) | Step 2 |
| `brand` | icons, colour candidates (page source and brand files first), font families, font files with their licence, brand docs | Steps 2, 5 |
| `release` | version and its file, latest tag, changelog | Steps 2–3 |
| `links` | the remote as https, homepage, store and marketing URLs, each with its source | Steps 2, 7 |
| `docs`, `run` | root docs and `docs/*.md`; how the product runs (`npm run …`, `make …`) | Steps 2, 5 |
| `earlier_runs` | `marketing-video/*/` folders: approved, published, facts present | Step 3 |

`repo: null` → the flow is unchanged: sources come from the user and the live page.

**Check:** the `context` JSON is read and every non-empty key is either used or named as not relevant in `product-facts.md`'s source list.

## Safety first

Read `agent_rules` before anything else. They say what never to run in this repo: commands that rewrite tracked data, publish, or touch the developer's real config. Run the product only through the commands in `run`, read-only ones first, and only in a sandbox (`HOME` and any config folder pointed at the project's `work/`, as one-command prefixes). Never commit, push, open an issue or PR, or write outside the project folder.

## Reading order (Step 2)

The product page still leads (`product-page.md`). The repo adds what the page doesn't show:

1. **The live page.** A `page_source` file that is the live page's source shows text the rendered page hides: closed FAQ answers, the script behind an animated hero (proof that its numbers are sample data), elements hidden by JS. Compare it with the live page; when they match, quote its line numbers as the page's.
2. **Store text** (`store_text`) cross-checks the live listing and gives other locales for a translated video. A store folder in the repo is a draft until it matches the live listing; a mismatch goes under `## Conflicts`, and the live page wins. When the live page can't be reached (offline, not public yet), the store text for the current version stands in: mark each `## Page order` line `(repo copy, live page not checked)` and say so at the script gate.
3. **The screenshot kit** (`screenshots`): render or copy it to match the live page. A folder marked `possibly_mockup` holds drawings, not captures: never present them as the product.
4. **README, CHANGELOG, latest tag.** For a release, the change comes from here.
5. **Method and value docs** (`docs`: SPEC, VALUES, ARCHITECTURE, a methodology doc) when the video explains how the product works. They add detail to a feature the page shows; they never add a feature.

Every fact still names its source, now often a repo path with a line number.

## Brand (Step 2, used in Step 5)

`brand` lists candidates, not decisions. In Step 2, write a `## Brand` section in `product-facts.md` with the accent, background, font and logo you pick, each with its source; Step 5 uses it.

- **Colour:** take the accent and background from the page source's custom properties or a brand doc (`brand.docs`). A `DESIGN.md` can be a CLI style guide rather than a visual brand: read it before using its colours.
- **Font:** use a family the page declares (`font_families`). Ship a font file only when its licence allows it (`fonts[].license`); otherwise fetch the same family from its official free source, or use the system fallback.
- **Logo:** an icon from `brand.icons` for the end card.

Each line names its source (file:line), for example `Accent #00ff41 (landing.html:198)`.

## The project folder

Inside a repo, the project folder is `<project_base>/<slug>/`, for example `./marketing-video/spring-promo/` at the repo root. `mvideo.py init` writes a `.gitignore` there for the large, regenerable files (`audio/`, `out/`, `work/`, `voice.wav`), so the plan files (`brief.md`, `product-facts.md`, `storyboard.json`, `scenes.html`, `PUBLISH.md`) can be committed by the user. The skill itself never commits.

## Earlier runs (Step 3)

When `earlier_runs` lists a folder with `has_publish: true`, ask once whether the user has results for that video; with numbers, use run-it-back mode. When it has `has_facts: true`, reuse its `product-facts.md` only after a freshness check: re-read each fact whose source file changed since (`git log -1 --format=%cs -- <file>`), and compare the version and tag with `release` now.

**Check:** a reused fact carries its re-checked source; a changed fact is updated or dropped.
