<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Simulation Showcase

> Build a product site whose home page is only a simulation of the product solving one problem:
> the problem, getting the product, using it, problem solved. How it works, docs, changelog,
> contact and the legal pages are separate pages, one click away in the navigation.

Version: 1.0.0

## Highlights

- **A home page that shows instead of tells:** headline, the simulation with its four steps, one action. Every other section moves to its own page
- **Four beats, always:** the failure, the install (or sign-up, key, package), the product at work, then the first action again, working
- **Not only for terminals:** a log mode for CLIs and daemons, a scene mode for web apps, APIs and libraries
- **Real output:** the story is run in a throwaway environment, then shortened; the stage always says that it is simulated
- **A tested player:** starts by itself, pauses, replays, jumps to a step, stops on the solved state. The whole story is in the HTML, so it reads without JavaScript, and reduced motion shows the finished state
- **Two checks:** a static one for structure, links, anchors and false claims, and a headless Chrome one at desktop, laptop and phone size with screenshots
- **New site or conversion:** an existing home page is replaced only after every section has a destination and moved anchors are repaired

## When to Use

| Say this... | Skill will... |
|---|---|
| "Make a landing page that shows my CLI fixing the problem" | Capture a real run and build the simulation site |
| "I want a home page like a demo, docs and changelog on other pages" | Build the home page plus the pages that apply |
| "Replace my landing page with a simulation" | List where each current section goes, then convert the site in place |
| "Build a showcase page for our API" | Show the caller's bug, the key, the request, then the caller working |

For a page made of persuasive copy sections (hero, benefits, pricing, FAQ), use `landing-page-generator`. For a video, use `marketing-video`.

## How It Works

```mermaid
graph TD
    A["Product and one problem"] --> B["Write the story: problem, start, use, solved"]
    B --> C["Run it for real in a throwaway environment"]
    C --> D["Build the home page from the capture"]
    D --> E["Build the other pages, set the look"]
    E --> F["Static check and browser check"]
    F -->|"fails"| D
    F -->|"passes"| G["Site folder and Final Report"]
    style A fill:#4CAF50,color:#fff
    style G fill:#2196F3,color:#fff
```

## Usage

```
/simulation-showcase
```

## Resources

| Path | Description |
|---|---|
| `references/story.md` | The four beats, the story table, how to shorten a capture |
| `references/surfaces.md` | Terminal, app screen, API, library: how to capture and rebuild each one; the stage label |
| `references/home-page.md` | Markup the player needs, timing, layout, the brief for `frontend-design` |
| `references/other-pages.md` | Which pages apply, what goes on each, converting an existing site |
| `references/checks.md` | What the scripts test, fixes, what to look at yourself |
| `assets/` | Home and page templates, the player, a neutral stylesheet |
| `scripts/check_site.py` | Static check, Python standard library only |
| `scripts/check_browser.mjs` | Browser check, Node standard library plus your Chrome or Chromium |

## Requirements

Python 3.9+ for the static check. Node 22+ and Chrome or Chromium for the browser check; without them the run reports those checks as untested. `frontend-design` is optional and sets the look.

## Output

A static site folder (`landing-page/` by default) that opens from disk or any static host, and a four-line Final Report: `Result`, `Evidence`, `Uncertainty`, `Decision`.
