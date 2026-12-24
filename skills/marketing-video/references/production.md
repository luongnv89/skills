# Production: the free kit

`scripts/mvideo.py` turns a storyboard into finished MP4s with free tools only:

- **Voice:** [edge-tts](https://github.com/rany2/edge-tts), Microsoft Edge's online read-aloud voices. Free and keyless; it needs network access.
- **Picture:** a headless Chrome or Chromium that renders `scenes.html` frame by frame.
- **Encoding:** ffmpeg, which assembles the frames, normalises the audio to −14 LUFS and encodes H.264/AAC.

Nothing is uploaded. There's no paid fallback: if a free tool is missing, the run stops with the fix, or produces the plan only.

## Commands

Run them from the skill folder, or give the full path to `scripts/mvideo.py`. `<dir>` is the project folder. `context` scans the folder you pass (no argument: the current folder), so pass the product's folder when you run it from the skill folder.

| Step | Command | Writes |
|---|---|---|
| Discover | `python3 scripts/mvideo.py preflight` | JSON: ffmpeg/ffprobe, the first Chrome that **really starts** (and whether it needs `--no-sandbox`, as in containers), uv, edge-tts, plus `fixes`. The Chrome that starts is cached (`chrome_cache`, under `$XDG_CACHE_HOME` or `~/.cache/marketing-video/`), so `render` reuses it without searching. `--chrome` is used alone (nothing else is tried if it doesn't start); `CHROME` is tried first and the search goes on if it doesn't start; with either set, the cache isn't read. A cached binary that fails gets one try in its other sandbox mode before the search. The cache is trusted only when this user owns it and nobody else can write it |
| Repo | `python3 scripts/mvideo.py context <product folder>` | Read-only JSON of what the product repo holds: store text, screenshot folders, page source, brand candidates, release, links, docs, earlier runs (`repo-context.md`). `repo: null` outside a repo |
| Scaffold | `python3 scripts/mvideo.py init <dir> [--example]` | `scenes.html`, `storyboard.json` and a `.gitignore` for `audio/`, `out/`, `work/` and `voice.wav` (an existing file is kept, never overwritten). By default a skeleton: the five beats as scenes `before`, `break`, `climb`, `turn`, `land` with an empty `vo` and a TODO title and intent, and the template's style and runtime with one empty TODO section per `storyboard.json` scene (a storyboard written first gives its own ids; delete `scenes.html` and re-run `init` to regenerate them). `--example` copies the fictional Acme Logs sample from `assets/template/` instead |
| Voice | `uv run --with edge-tts python3 scripts/mvideo.py voice <dir>` (or `python3 …` when `edge_tts` is importable) | `audio/<scene>.mp3`, `voice.wav`, `timeline.json` (scene times, word times, caption chunks, and per voiced scene the silence threshold its onset trim used, `onset_db`). It stops with `Error:` while the storyboard holds a `TODO` (title, intent, a scene's `vo` or `beat`) or an empty `vo`; leave `vo` out of a scene meant to be silent |
| Voice, none | `python3 scripts/mvideo.py voice <dir> --silent` | `timeline.json` from each scene's `min`; no captions. An empty `vo` passes, a `TODO` doesn't |
| Preview | `python3 scripts/mvideo.py preview <dir> [--format vertical\|landscape\|square\|all] [--no-guides] [--chrome PATH]` | `out/preview/<format>-sheet.jpg`: one frame per `check` sheet tile, tiled the same way, without a render (a few seconds per format). It uses `timeline.json` when there is one, else each scene's `min` with no captions, so it needs no voice. The safe-zone margins (the page's `--pad-*`) are tinted, with a dashed line at their edge; `--no-guides` leaves them out. It never writes `out/*.mp4` |
| Render | `python3 scripts/mvideo.py render <dir> --format vertical\|landscape\|square\|all [--music FILE] [--chrome PATH]` | `out/<format>.mp4` |
| X cut | `python3 scripts/mvideo.py x <dir>` | `out/x.mp4` (720×1280) and `out/x-landscape.mp4` (1280×720), downscaled from the rendered cuts |
| Check | `python3 scripts/mvideo.py check <dir>` | `out/report.json` and `out/qa/<format>-sheet.jpg`; exit 2 on a blocker. A `TODO` or `Acme` left in `scenes.html` is a `warning:` (the report's top-level `warnings`), never a blocker |
| Transcribe | `uv run --with faster-whisper --with 'av>=14,<16' python3 scripts/mvideo.py transcribe <dir> [--model NAME] [--threshold 0.15]` | `out/transcript.json`: what a local faster-whisper model (free, no account; the model downloads once) heard in `voice.wav`, split into scenes by the `timeline.json` times and compared with each `vo` line. A scene whose word error rate is over the threshold is flagged, with the expected and heard text side by side; a product name (a `pronounce` key, a word with two capitals like `IDD`, or a capitalised word inside a sentence) that wasn't heard flags its scene and is listed first, with the `pronounce` fix. A one- or two-letter difference at a word's edge ("fix" / "fixed") is a merged sound: listed under `listen`, not counted. The model is `small.en` for an English voice (`base.en` misheard "IDD" in a real run), else `small`. Exit 2 when a scene is flagged. The PyAV pin stays: newer PyAV releases break faster-whisper |

Every error prints `Error:` plus `Fix:` and exits 1. Render time on a laptop-class CPU is about 3 s per second of video per format (a 13.5 s cut took ~40 s).

## storyboard.json

```json
{
  "title": "…", "intent": "launch | release | promo | evergreen",
  "voice": { "name": "en-US-AndrewNeural", "rate": "+8%" },
  "pronounce": { "logsnap": "log snap" },
  "scenes": [
    { "id": "hook", "beat": "hook", "vo": "One spoken line.", "min": 2.0, "pad": 0.25 }
  ]
}
```

- **`id`**: lowercase letters, digits and dashes, unique. It must match a `<section data-scene="id">` in `scenes.html`, and the order is the same.
- **`vo`**: the spoken line. Write numbers the way they should be said ("forty", "two point five"): `voice` warns on a decimal like `2.5`, which splits the captions. Captions use the script's own punctuation to break at sentence ends.
- **`pronounce`** (optional): one word → how the voice should say it. The voice reads the respelling; the captions keep the written word. Use it for product names the voice gets wrong.
- **`min` and `pad`**: a scene lasts `max(min, speech + pad)` seconds, rounded to whole frames. `pad` is 0–2 s.
- **`beat`**: free text naming the script beat (hook, problem, story, turn, `payoff: <page line>` for a page feature, land, cta). The kit doesn't read it; it is for the reviewer.
- **Voice:** pick one with `uvx edge-tts --list-voices` (any locale; for example `fr-FR-DeniseNeural`, `vi-VN-HoaiMyNeural`). The `rate` range that sounds natural is −10% to +15%, always written as a signed percentage (`"+8%"`; on the command line `--rate=-5%`); the kit rejects anything else before calling the voice. When the free service drops a request, the kit retries the same voice 3 times. If that voice still fails, it re-voices **every** scene with a fallback voice of the **same locale** (never another language), prints a warning, and records the voice used per scene in `timeline.json`. With no fallback left, it stops with `Error:` and a fix.

## scenes.html

Start from the `scenes.html` that `init` writes (the template's style and runtime, one TODO section per scene; `init --example` gives the worked Acme sample). The contract:

- One `<section data-scene="ID">` per storyboard scene. Classes `light` and `brand` switch the background.
- Any element can carry:
  - **`data-in="0.4"`**: when it appears, in seconds after the scene start. An element without `data-in` is fully visible on the scene's first frame, so put the hook's first line in one of those: frame 0 then shows it. A `.type` element starts nearly empty and a `.count` starts at 0, so never use them for the hook's first line.
  - **`data-fx="rise|pop|fade|zoom|type|count|none"`**: how it appears. `.type` types its text out over `data-dur` seconds, and `.count` counts up to `data-to`.
  - **`data-out="2.5"`**: when it disappears.
- **Building blocks:** `.kicker`, `.big`, `.mid`, `.small`, `.hl` (accent), `.list` (numbered list with `<span>01</span>`), `.term` (terminal: `.p` prompt, `.ok`, `.bad`, `.dim`), `.shot` (screenshot with `<img>`), `.phone` (phone frame that fits the vertical safe area), `section.phone-hero` (a big portrait phone screenshot plus its caption, `product-page.md`), `.split` (`.before` and `.after`), `.tag`, `.stat`, `.end` + `.url` (end card).
- **Brand:** set `--accent`, `--bg`, `--fg` and `--font` in `:root`. Use one accent colour, as in the source style.
- **Pure function of time.** No CSS transitions or animations, no `setTimeout`, no video elements, no web fonts or images from the network: the renderer seeks every frame. Keep every image in `<dir>` and reference it relatively.
- **Fonts:** a font the machine lacks falls back silently (the template's Inter is often missing on Linux). For the product's own font, copy its `.woff2` into `<dir>` (only one whose licence allows it, such as OFL) and load it locally: `@font-face { font-family: "Brand"; src: url("fonts/brand.woff2") format("woff2"); }`, then put `"Brand"` first in `--font`.
- **Safe zones:**
  - The vertical layout keeps text out of the top 270 px, the bottom 680 px, the left 120 px and the right 300 px of 1080×1920, where the platform UI sits. The platforms only need 120 px on the right above y = 840 (`references/platforms.md`); the template uses 300 px at every height to keep one simple column.
  - Captions sit just above the bottom zone.
  - Landscape and square use smaller margins.
- **Captions:** drawn automatically from the voice timings, 1–3 words per chunk, with the spoken word in the accent colour. `data-captions="off"` on a section hides them, for example on an end card that only shows the URL.

### Real product visuals

Use real screens of the product, never invented UI. For a launch or promo, the product page's own screenshot set comes first (`product-page.md`); the captures below cover the rest: a product without a page set, a release, or feature scenes beyond the page's screens.

- **Web product:** `<chrome> --headless=new [--no-sandbox] --hide-scrollbars --window-size=1280,800 --screenshot=<dir>/shot-home.png <url>` (the binary is the one `preflight` found). Put it in a `.shot` or `.phone` block.
- **CLI product:** run the real command in this run's work folder (*Clean-up* below), copy the real output into a `.term` block and shorten it with `…`. Never edit a number in it.
- **Something you can't capture:** say so in the brief, and use text and icons instead of a fake screenshot.

### Music

Optional, and only a local file the user has the rights to (`--music track.mp3`). It's mixed at 12% under the voice and looped. The kit never downloads music, and trending platform sounds can only be added in the platform's own app. With third-party music, keep the YouTube Shorts upload ≤ 60 s: `check` warns when it isn't.

## QA loop (before you show anything)

Before the first render, run `preview` and read each `out/preview/<format>-sheet.jpg` as in step 2 below. Text inside a tinted margin sits under a platform's buttons or captions. Fix `scenes.html` and preview again; render once the sheets are clean.

1. Run `check`. Any blocker (size, codec, audio, fps, length vs timeline) gets fixed and re-rendered.
2. Open `out/qa/<format>-sheet.jpg` with the image tool. Tile 1 is frame 0, tile 2 the end of the first scene (after its reveals), and the others the middle of each later scene. Check:
   - **Frame 0:** the hook text is readable on frame 0, with no blank, logo-only or half-typed frame.
   - **Text placement:** no text is cut off, none is inside the safe-zone margins, and the captions don't cover the main text.
   - **New information:** every scene's tile shows something new. Two near-identical tiles mean dead space: merge or cut. Tiles 1 and 2 are both the first scene, so they match when the hook is static: that is not dead space.
   - **The end:** it is the Land (the new normal) or the URL card, never a logo outro.
3. Listen once to `voice.wav`, or, when no one can listen, run `transcribe` (the command above, free and local): it compares what whisper hears with the `vo` lines scene by scene. Fix each misheard product name it lists first by adding it to the storyboard's `pronounce` map ({"asm": "A S M"}), which changes only what the voice says, never the captions; listen to the `listen` pairs, and re-read every flagged scene's expected and heard text *(practitioner: Startup Ideas Podcast, the transcribe-and-diff check)*.
4. Fix the cause in `storyboard.json` or `scenes.html`, re-run from `voice` (lines changed) or `render` (picture only), then run `check` again.

## Failures

| Symptom | Fix |
|---|---|
| `edge-tts gave no audio` (close code 1006, 403) | The free service rate-limited or dropped the request. Wait a minute and re-run `voice`, or pass `--voice` with another voice. As a last resort, run `--silent` for a captions-only cut and say so. |
| `no Chrome/Chromium starts here` | `preflight` lists each candidate and why it failed (missing libraries, sandbox). Install Chrome or Chromium, or `npx @puppeteer/browsers install chrome-headless-shell@stable`, or run `preflight` once with `CHROME` set to a binary that starts: later commands reuse it from the cache. A cached binary that fails gets one try in its other sandbox mode; if it still doesn't start (deleted, broken by an update), a fresh search runs. |
| `scenes.html never set window.__ready` | A remote font or image, or a script error. Open the file in a browser, fix the console error, and keep assets local. |
| `scenes.html script error: … no <section data-scene>` | A storyboard scene id is missing from `scenes.html`. Add the section, or fix the id. |
| `ffmpeg failed` | Use an ffmpeg built with libx264 and aac (`ffmpeg -encoders \| grep -E 'libx264\|aac'`). |
| `check` warns `over <platform>'s N s limit` | Cut a shorter storyboard for that platform. Never speed up the voice past +15% to fit. |
| loudness warning | Usually a very short or very quiet voice track. Re-run `voice`; don't add gain by hand. |

## Clean-up

Captures of the running product (its sandbox `HOME`, config and output) go in one folder per run, `<dir>/work/<YYYYMMDD-HHMM>/`: create it before the first capture and print its path. It isn't needed once the capture is in `scenes.html` or saved as an image in `<dir>`.

Run this at every end: the package is done, the run is plan-only, the user stops or rejects the script for good, or a step fails and the run ends. Waiting at the script gate is not an end. If the user will resume the run, keep the folder and give its path, size and that reason.

```bash
dir="<the project folder>"; run="<the YYYYMMDD-HHMM name this run created>"
case "$run" in ''|*[!0-9-]*) echo "not deleted, bad name: $run" ;;
  *) if [ -d "$dir/work/$run" ] && [ ! -L "$dir/work" ] && [ ! -L "$dir/work/$run" ]; then
       du -sh "$dir/work/$run"; rm -rf -- "$dir/work/$run"; rmdir "$dir/work" 2>/dev/null
     fi ;;
esac
# Older leftovers, idle for a day: listed only.
{ if [ "$(basename "$(dirname "$dir")")" = marketing-video ]; then find "$dir/.." -mindepth 2 -maxdepth 2 -type d -name work -user "$(id -un)"
  elif [ -d "$dir/work" ]; then find "$dir/work" -mindepth 1 -maxdepth 1 -type d -name '20[0-9]*-[0-9]*' -user "$(id -un)"; fi
  find "${TMPDIR:-/tmp}/" -mindepth 1 -maxdepth 1 -type d -name 'mvideo-chrome-*' -user "$(id -un)"; } |
while IFS= read -r old; do [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"; done
```

- **Kept, never deleted here:** everything else in `<dir>` (`audio/`, `out/` and `voice.wav` are outputs), and the shared caches. In the final reply, give the path, `du -sh` size and reason of `<dir>` and of each cache this run used:
  - `chrome.json`, the path `preflight` prints as `chrome_cache` (none when it is `null`): later runs skip the Chrome search.
  - The whisper model, when `transcribe` downloaded one: later checks reuse it. It is the `models--*faster-whisper-<model>` folder in `$HF_HUB_CACHE`, else in `hub/` under `${HF_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/huggingface}`. If it isn't there, write `location unknown`.
  - uv's cache, when `uv run` or `uvx` ran: the folder `uv cache dir` prints. The size is the whole folder's, because all uv projects share it.
- **Older leftovers:** a `work/` of an earlier run (in a project folder elsewhere, only its dated subfolders, since other `work/` folders there may be the user's), or a `mvideo-chrome-*` profile a killed render left. Offer them with their sizes in the final reply and delete one only on the user's explicit yes.
- A denied or failed deletion is not tried another way: report the path and size.
