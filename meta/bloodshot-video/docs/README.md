<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It lives outside the skill folder and is never installed or loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Bloodshot Video

> Make a short 3D film in code on an Apple Silicon Mac: path-traced objects, your real product screens, titles and synthesized sound, rendered by the open-source [Bloodshot](https://github.com/anomalyco/bloodshot) engine.

Version: 1.0.0

## Highlights

- **Starts from a film that works.** Two templates (a card and hero object, or the same with flowing liquid) compile and pass the engine's verifier before you change a word, in landscape and vertical.
- **Path tracing only where it pays.** Each shot is marked `3d` or `flat`. Reading shots stay sharp and render about five times faster.
- **Resumable renders.** Shots render one by one and join without re-encoding. A stopped render continues where it left off.
- **Two approval gates.** You see the storyboard before the film is written, and stills, a draft and a time estimate before the long render.
- **Checks the finished MP4.** Frame count, flash safety, loudness, sound on cue, and a sheet of decoded frames on both sides of every cut.
- **Never posts.** It writes files in one project folder.

## When to use

| Say this... | Skill will... |
|---|---|
| "Make a 3D launch video for my app with Bloodshot" | Storyboard it, build it from the template, render and check it |
| "Turn our logo into a 3D reveal, vertical for Reels" | Model the mark as a solid and lay it out for 1080×1920 |
| "Make the key bleed down the screen, then stop it" | Use the liquid template: runs, drips and a slow-motion burst |
| "A quick promo with a voice-over" | Not this skill: use `marketing-video` |

## How It Works

```mermaid
graph TD
    A["Preflight and engine setup"] --> B["Storyboard (you approve)"]
    B --> C["Capture real screens, fake data"]
    C --> D["Write the film, verify until CLEAN"]
    D --> E["Stills, draft, time estimate (you approve)"]
    E --> F["Render shot by shot"]
    F --> G["Check the finished MP4"]
    style A fill:#4CAF50,color:#fff
    style G fill:#2196F3,color:#fff
```

## Usage

```
/bloodshot-video a 15 second launch film for Acme, landscape and vertical
```

## Requirements

- Apple Silicon Mac, macOS 15 or later, Xcode Command Line Tools
- ffmpeg and ImageMagick (`brew install ffmpeg imagemagick`), Python 3.9+
- About 5 GB free. The first run clones the engine at a pinned commit and runs its installer, which downloads a prebuilt compiler. The skill asks first.

## Resources

| Path | Description |
|---|---|
| `scripts/bsv.py` | Setup, build, verify, stills, estimate, render and check |
| `assets/template/` | Two starter films, the vertical layout, the 3D kit and the liquid kit |
| `references/` | Story and layout, safe capture, film structure, recipes, checks |

## Output

A project folder with the film's source, the assets, one MP4 per format (H.264 + AAC, 60 fps), a check report, a sheet of decoded frames, and the steps to render it again.

## Limits

- Tested on one Mac model (M1 Max) with one engine commit. Bloodshot is young and changes often, so the commit is pinned.
- No voice-over, stock footage or character animation.
- The agent can't hear the soundtrack. Listen before you post.
