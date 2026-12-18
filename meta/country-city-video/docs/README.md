<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Country / City Video

> Make a short montage (20 s by default, or a vertical reel) of any country, region or city: a curated shot list, AI or Wikimedia Commons images, titled slides that cut faster and faster, public-domain music and a full credits file.

Version: 1.0.0

## Highlights

- **About 27 slides in 20 seconds.** A hero shot, about 24 scenes (landscapes, landmarks, towns, food, culture) with cuts speeding up from 0.85 s to 0.38 s, a "this is…" closer and the place name over its night icon.
- **Title-card look.** A serif title in the local language with exact diacritics, plus a small spaced English subtitle. The "sky band" layout pushes each photo down and extends its sky, so text never covers the subject.
- **AI or real photos.** The skill uses an image-generation tool when one is available. Otherwise it uses Wikimedia Commons photos, filtered to CC0, public domain, CC BY and CC BY-SA, with contact sheets for picking and an identity check so the photo shows the place it names.
- **Public-domain music.** It suggests pieces that fit the place, finds a public-domain recording, starts the excerpt at a musical onset, fades it out and normalises to −14 LUFS. A silent cut is kept too.
- **Full credits.** `CREDITS.txt` lists the work, author, licence and URL for every image and track.
- **Never posts.** It writes files only.

## When to use

| Use it for | Use something else for |
|---|---|
| "Make a 20 s video of Japan / Lisbon / Provence" | Product launch or promo videos (`marketing-video`) |
| A place montage in the style of a video you saw | Editing your own footage or a vlog |
| A vertical reel for Instagram/TikTok (`1080x1920`) or another length (`plan.length`) | A single poster or image |

## How it works

```mermaid
flowchart LR
  A[Preflight] --> B[Shot list → plan.json]
  B --> C{Image generator?}
  C -- yes --> D[AI images]
  C -- no --> E[Commons search → contact sheets → pick]
  D --> F[fetch + CREDITS.txt]
  E --> F
  F --> G[compose → review overview]
  G --> H[render video.mp4]
  H --> I[music → video_label.mp4]
```

## Usage

```
/country-city-video Japan
/country-city-video Paris, calm music, vertical
make a 20 second video like this one but for Portugal
```

## Requirements

- Python 3.9+ (standard library only)
- ffmpeg and ffprobe
- ImageMagick 7 (`magick`)
- Network access to Wikimedia Commons
- Optional: an image-generation tool for the AI branch

## Resources

- `scripts/ccvideo.py`: preflight, check-plan, search, pick, fetch, compose, render, music-search, music
- `references/`: plan-schema, shot-list, ai-images, music, review

## Output

- `<slug>-video/video.mp4`: the silent cut
- `<slug>-video/video_<label>.mp4`: the cut with music
- `<slug>-video/CREDITS.txt`: credits for every image and track
- `frames/overview.jpg` and `check.jpg`: review sheets
