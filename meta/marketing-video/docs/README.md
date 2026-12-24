<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Marketing Video

> Plan and render short marketing videos for your products: a launch video, a release announcement, a promo for a product that is out, or an evergreen video people actually watch. It covers X, TikTok, Instagram and Facebook Reels, and YouTube, with free AI voice and visuals.

Version: 1.6.0

## Highlights

- **Strategy first.** It follows Tuan Le's "boring, repeatable" method, with sources in `references/strategy.md`:
  - ask "why" until you reach the viewer's life;
  - borrow a format people already watch and add one break in the pattern;
  - script idea → hook → problem → story → payoff;
  - add new information in every scene and caption everything;
  - read the metrics, then run the same format back with a better angle.
- **The product is never the hook.** For launch and release videos the viewer is the hero, and the product arrives at the turn (the "hero swap"). The video ends on the new normal, with no logo outro.
- **A script gate.** You see the brief, three hook options and the script before anything renders.
- **Free tools only:**
  - an edge-tts voice (many languages);
  - a local headless Chrome that draws the HTML scenes and word-by-word captions frame by frame;
  - ffmpeg for assembly and −14 LUFS audio.
  - No paid API or stock library, and no account.
- **The product page leads.** For a launch or promo of a product with a store listing or landing page, the video shows the page's main features in the page's order, uses each of its screenshots once (big enough to read, with the `phone-hero` layout), and reuses its wording.
- **Uses the repo it runs in.** Run from inside the product's repository, `mvideo.py context` finds the store text, screenshot folders, the landing page's source, brand colours, fonts and icon, the version and tag, links and earlier runs, without being told where they are. The project folder goes in `./marketing-video/<slug>/` at the product root (the repo root, or the app's folder in a monorepo), with a `.gitignore` for the large render files, so the plan files can be committed.
- **Real product visuals only:** real screenshots and real command output, never invented UI or numbers.
- **Per-platform output:**
  - a 1080×1920 vertical cut for TikTok, Reels and Shorts;
  - a 720×1280 copy of it for X;
  - a 1920×1080 landscape cut for YouTube;
  - post copy within each platform's limits;
  - the AI-content label to switch on;
  - a metric → fix table for the next video.
- **Never posts.** You upload the files yourself.

## Usage

```
/marketing-video make a launch video for <product> (repo, URL or one line)
/marketing-video release video for v1.4 — see CHANGELOG.md
/marketing-video my last video got 12k views, 3 s average watch time, 0 shares — make the next one
```

## Requirements

All free:
- Python 3.10+;
- ffmpeg with libx264 and aac;
- a Chrome or Chromium that runs headless (`chrome-headless-shell` works);
- `uv`, or `pip install edge-tts`, for the voice, which needs network access.
- optional: `uv run --with faster-whisper --with 'av>=14,<16'` for `mvideo.py transcribe`, which hears the voice back locally and checks it against the script.

`python3 scripts/mvideo.py preflight` shows what your machine has and how to add what's missing. Without a renderer, the skill still writes the brief, the script and the post copy.

## Files

- `SKILL.md`: the 8-step workflow.
- `references/strategy.md`: the method, hook rules, five beats, intents, and metric → fix.
- `references/product-page.md`: the product page leads: page order, feature choice, its screenshots and the phone-hero layout.
- `references/hooks-and-testing.md`: the hook bank, hook testing and the never-adopt list.
- `references/production.md`: the kit's commands, the storyboard and scene contract, and the QA loop.
- `references/platforms.md`: specs, safe zones, length caps and labels.
- `scripts/mvideo.py`: preflight, context, init, voice, preview (a layout sheet per format, no render), render, x (the 720p X cut) and check.
- `assets/template/`: the scene template and a storyboard skeleton.

## Tests

`cd meta/marketing-video && python3 -m unittest discover -s tests -p 'test_*.py'` (97 tests). The render tests run where ffmpeg and a working Chrome are present (set `CHROME=<path>` to pick one; the tests keep their Chrome cache in a temp folder), and need no network.
