<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# SEO & AI Bot Optimizer

> Audit and optimize website codebases for search engines and AI discovery systems.

## Highlights

- Detect project framework (Next.js, Nuxt, Astro, Hugo, SvelteKit, etc.)
- Run automated scans across 4 categories with severity-based reporting
- Research latest SEO and AI bot best practices via web search
- Handle large codebases by sampling representative files
- Hand off to `/website-agent-readiness` for a live-site agent-readiness score
- Read a Search Console export you supply (long questions, high-impression low-click queries, positions 8 to 15, branded impressions, the Generative AI performance report) and a by-hand log of what AI assistants name and cite, and turn both into recommendations you write on the pages that already rank
- Under `/search-optimizer` with a URL and no repo, audit the captured live evidence only and list fixes as "needs source repo"
- Close every run with a four-line Final Report (Result, Evidence, Uncertainty, Decision) and a COMPLETE, PARTIAL or BLOCKED status
- **Page titles and share images that earn the click:** every page title the plan adds or rewrites comes as a chosen title plus 2 alternatives checked against a 7-item hook checklist (built on the article's 5 steps), inside the 50-60 character and keyword rules, and `og:image` points only at a real screenshot with `og:image:alt`; nothing is written before you approve the plan.

## When to Use

| Say this... | Skill will... |
|---|---|
| "Optimize for SEO" | Run full audit and apply fixes |
| "Audit SEO" | Scan for issues without modifying |
| "Add structured data" | Implement schema.org markup |
| "Optimize for AI bots" | Check robots.txt per crawler (blocks confirmed intentional); offer llms.txt as optional |
| "Check the live site too" | Hand off to `/website-agent-readiness` (Step 8) |
| "What do my Search Console queries say?" | Mine the supplied export with `scripts/gsc_queries.py`; recommendations only, never a page per query |

## How It Works

```mermaid
graph TD
    A["Detect Framework"] --> B["Audit Files"]
    B --> C["Research Best Practices"]
    C --> D["Report Findings"]
    D --> E["Plan Improvements"]
    E --> F["Implement Changes"]
    F --> G["Validate Results"]
    G --> H["Agent-Readiness Handoff<br/>(/website-agent-readiness)"]
    style A fill:#4CAF50,color:#fff
    style G fill:#2196F3,color:#fff
    style H fill:#9C27B0,color:#fff
```

## Installation

Install via [npx (Vercel)](https://www.npmjs.com/package/skills):

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill seo-ai-optimizer
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:skills/seo-ai-optimizer
```

## Usage

```
/seo-ai-optimizer
```

## Resources

| Path | Description |
|---|---|
| `agents/auditor.md` | Scan codebase and generate comprehensive SEO & AI bot audit report |
| `agents/researcher.md` | Identify framework-specific best practices and improvement opportunities |
| `agents/implementer.md` | Apply SEO fixes (meta tags, robots.txt, JSON-LD, sitemaps, optional llms.txt) |
| `agents/validator.md` | Validate fixes and confirm improvements in generated report |
| `references/` | Framework-specific configs and SEO checklists |
| `references/final-report.md` | Final Report status rules, examples, fill rules and reader checks |
| `references/step-reports.md` | Per-step completion report templates |
| `references/hooked-titles-and-media.md` | Hooked titles and media: page title options under the SEO rules, and a real `og:image` with alt text |
| `evals/evals.json` | Trigger and behavior eval cases (happy-path, edge, negative-trigger) |
| `scripts/` | Automated scanning and validation scripts |

## Requires

Step 8 invokes [`website-agent-readiness`](../../../skills/website-agent-readiness/). Install it with `asm install github:luongnv89/skills:skills/website-agent-readiness`; without it, Steps 1-7 still run and Step 8 is skipped.

## Output

The JSON files the agents pass to each other are deleted from your project when the run ends.

- SEO & AI Bot Audit Report with Critical/Warning/Info findings
- Prioritized improvement plan with implementation checklist
- Applied fixes: meta tags, robots.txt, JSON-LD, sitemaps, optional llms.txt
- Validation results confirming improvements
- Live-site agent-readiness score and `agent-ready-plan.md` (Step 8), or a stated reason it was skipped
- A closing Final Report with the run status, the checks that ran, open uncertainty and the next decision
