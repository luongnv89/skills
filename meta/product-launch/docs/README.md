<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Product Launch

> Turn your landing page and codebase into a launch plan across 50 launch sites. Once you approve the plan, it writes the setup guides, posts, pitches and a dated checklist for each site.

## Highlights

- Reads your landing page and, when present, your codebase. It builds a **Product Profile** in which every fact has a source, and nothing is invented.
- Gates and scores **all 50 sites** from a curated list (Product Hunt, Hacker News, Reddit, GeekNews, BetaList, Uneed, DevHunt, AlternativeTo, G2, the AI directories and more) plus your own X, LinkedIn and email list. Each skip gets a reason.
- Re-checks the prices, queues and rules of the shortlisted sites at run time, because launch sites change often.
- **Stops for your approval** before writing anything except the plan.
- Plans one **launch story** with you (hero, villain, contrarian take, who will love it and who will hate it), built from sourced facts and your own answers, never invented, and reused in every post.
- Offers opt-in **campaign tracks**, each with a lead time: a launch video, a launch-day invite to friends, a private supporter list, co-launch partners, earned media, an in-person event, paid amplification you run yourself, and a story owner. A track that needs more time moves the launch date.
- Every paid, gifted or relationship-based post carries a clear disclosure in the post itself (US FTC guidance). No fake accounts, bots or engagement pods, and your contacts' names never go into the kit.
- Writes a `launch-kit/` folder:
  - a copy bank (the launch story, plus taglines and descriptions at every length the sites ask for, pitches and FAQ answers);
  - one setup and launch guide per site, with paste-ready fields;
  - an assets checklist;
  - a dated checklist from L-21 to L+30.
- Follows each site's rules:
  - Hacker News bans AI-written text, so you get a brief to write from, not a post.
  - No copy ever asks for votes.
  - Badge-gated free tiers are spelled out.
- `scripts/check_kit.py` checks every field against its site's character limit before you paste anything.
- **Product Hunt through its official MCP** (opt-in): when the MCP is connected, the skill builds a private draft from the approved kit, uploads the images, shows what is missing, and submits only after you answer "Submit exactly this" to the preview the MCP returns. Product Hunt's CEO says MCP launches are 3 times more likely to be featured (his claim, X, 2026-11-13). Without the MCP you get the install steps and the paste-ready guide.
- **Hooked titles and launch visuals:** the Product Hunt tagline, the X post, the LinkedIn opening and the email subject each come as a chosen line plus 2 alternatives checked against a 7-item hook checklist (built on the 5 steps Stop, Stay, Feel, Finish, Send), and every post channel gets one real screenshot or demo with alt text. Founder-voice sites like Hacker News still get no wording, and no title promises what the product facts cannot back.

## When to Use

| Say this...                                          | Skill will...                                                                 |
| ---------------------------------------------------- | ----------------------------------------------------------------------------- |
| "Help me launch my product — where should I launch?" | Score all 50 sites against your product and propose a tiered launch plan     |
| "Prepare my Product Hunt launch"                     | Plan just Product Hunt (plus the top 3 other fits), then write its guide      |
| "Write my Show HN post"                              | Explain HN's rule against AI-written posts and give you a founder-voice brief |
| "The launch plan is approved — write the kit"        | Resume from `launch-kit/launch-plan.md` and write every guide and the checklist |

## How It Works

```mermaid
graph TD
    A["Product Profile from landing page + code"] --> B["Gate and score 53 platforms"]
    B --> C["Live check of shortlisted sites"]
    C --> D["Write launch-plan.md and stop for approval"]
    D --> E["Copy bank, then one guide per site"]
    E --> F["check_kit.py + fresh reviewer"]
    F --> G["Optional: gh repo metadata, sibling skills"]
    G --> H["Result / Evidence / Uncertainty / Decision"]
    style A fill:#4CAF50,color:#fff
    style H fill:#2196F3,color:#fff
```

## Installation

Install with [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:extras/product-launch
```

Optional helpers:

- `gh` sets GitHub topics, description and homepage, after a second yes.
- `/landing-page-generator`, `/logo-designer` and `/seo-ai-optimizer` fill in a missing
  landing page, logo or link-preview tags, only if you opt in.

## Usage

```
/product-launch
```

Give it a landing page URL or file, and run it from the product's repository when there is one. You can name a launch date and a budget. Without them, it proposes a date and plans free paths only, listing paid upgrades as options.

## Resources

| Path                                    | Description                                                                                          |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `references/plan-and-reports.md`        | Gates, the 0–10 fit score, tiers and caps, the 53-row platform index, the launch-week scheduling rules, then the plan template, approval question, kit README, step reports and final report |
| `references/platforms-core.md`          | Product Hunt, Hacker News, Reddit (a 19-subreddit rules table), GeekNews, Indie Hackers, Slashdot, Hashnode, GitHub, own channels |
| `references/platforms-launch-boards.md` | 20 launch boards: prices, queues, cadence, field limits, badge rules                                 |
| `references/platforms-directories.md`   | Directories, review sites (G2, Capterra), AI directories, Crunchbase, Wellfound                       |
| `references/product-profile.md`         | The explorer's contract: Profile, Launch blockers and Assets tables                                  |
| `references/launch-kit.md`              | Kit layout, field markers, copy rules, platform-guide and founder-voice templates, writer and reviewer contracts |
| `references/launch-story.md`            | Launch story, the three-part copy test, the X launch-post checklist, opt-in campaign tracks and the L-day rule, the disclosure rule, supporter privacy |
| `references/hooked-titles-and-media.md` | Hooked titles and media (after Tuan Le's storytelling article): the 5 steps, the checklist, title options with 2 alternatives, one real launch visual with alt text, and where each applies in the kit |
| `scripts/check_kit.py`                  | Checks field limits, placeholders, vote requests and founder-voice files (`--self-test` included)    |

The platform facts were verified on 2026-10-22 from each site's own pages. Each run re-checks the sites it shortlists.

## Output

- `launch-kit/launch-plan.md`: the Product Profile, the fit table for every site, the tiered plan, what was skipped and why, the timeline, the budget and the assumptions. It is the only file written before you approve.
- `launch-kit/README.md`: your next 3 actions and a dated checklist.
- `launch-kit/copy-bank.md`: the launch story, taglines, descriptions, pitches and FAQ answers, each with its length limit.
- `launch-kit/assets.md`: every logo, screenshot and video size each site needs, and what you already have.
- `launch-kit/platforms/<site>.md`: setup steps, paste-ready fields, the post, launch-day steps, the rules that get you removed, and sources.

The run ends with a `Result:` line (COMPLETE, PLAN READY, PARTIAL or BLOCKED), followed by Evidence, Uncertainty and Decision. The skill never posts, signs up, votes or pays for you, with one exception: when Product Hunt's official MCP is connected and you opt in, it builds a private Product Hunt draft, lists what is missing, and submits it only after you approve the exact preview the MCP returns.
