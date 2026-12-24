# Subagent Architecture

When the Agent tool is available, this skill uses a 4-phase, multi-agent architecture optimized for large websites.

## Phase 1: Auditor Agent
**Purpose:** Run automated SEO audit and manual review checklist

This agent:
- Scans website files for technical SEO issues (meta tags, headings, canonical URLs, structured data)
- Checks project-level files (robots.txt per crawler, sitemap.xml, optional llms.txt, ai-plugin.json)
- Performs manual review of content quality, internal linking, and framework configuration
- Creates seo-audit.json: a complete machine-readable inventory of all SEO issues with severity levels

**Output artifact:** `<output-dir>/seo-audit.json` when the orchestrator passed `output-dir`, else `<project_root>/seo-audit.json`

## Phase 2: Researcher Agent
**Purpose:** Fetch latest SEO and AI-bot best practices via web search

This agent:
- Performs 4+ targeted web searches covering SEO best practices, meta tags, AI-bot directives, framework-specific guidance
- Synthesizes findings into actionable recommendations
- Compares research against audit findings to identify gaps
- Creates seo-research-findings.json: structured research results and recommendations with citations

**Output artifact:** `<output-dir>/seo-research-findings.json` when the orchestrator passed `output-dir`, else `<project_root>/seo-research-findings.json`

## Phase 3: Implementer Agent
**Purpose:** Apply user-approved changes per category (meta tags, robots.txt, llms.txt only if the user chose it, structured data, sitemaps)

This agent:
- Receives user-approved list of improvements to apply
- **Follows Safety Protocol:** Generates diffs and requests confirmation for each file modification
- Implements changes categorized by type (meta tags, robots.txt, AI bot directives, JSON-LD, sitemap, etc.)
- Handles framework-specific implementation (Next.js, Nuxt, Astro, Hugo, SvelteKit, static HTML)
- Produces modified source files ready for testing

**Output:** Modified project files with git-ready changes (diffs confirmed by user)

## Phase 4: Validator Agent
**Purpose:** Re-run audit on modified site, return before/after comparison

This agent:
- Re-runs the audit script on the modified website
- Produces before/after comparison showing what was fixed
- Validates critical files (robots.txt syntax, JSON-LD validity, canonical URLs, image links)
- Creates seo-validation-report.json: detailed delta report with recommendations for remaining work

**Output artifact:** `<output-dir>/seo-validation-report.json` when the orchestrator passed `output-dir`, else `<project_root>/seo-validation-report.json`

## Data Flow

```
Website Project
    ↓
[Auditor] → seo-audit.json
    ↓
[Researcher] → seo-research-findings.json
    ↓
(User reviews & approves improvements)
    ↓
[Implementer] → Modified source files
    ↓
[Validator] → seo-validation-report.json
    ↓
(User reviews improvements & validates results)
```

Each agent is self-contained, with clear responsibilities and structured outputs that can be reviewed independently.

## Clean-up

`seo-audit.json`, `seo-research-findings.json` and `seo-validation-report.json` only pass data between the agents. With `output-dir`, leave them: the orchestrator owns that folder. In `<project_root>`:

1. **Before Phase 1**, record which of the three names already exist. They are the user's or an earlier run's: show each with its `du -sh` size and ask before overwriting it. Without a yes, keep it and run the audit in one conversation, which writes none of these files.
2. **When the run ends**, right before the Final Report, delete exactly the ones this run wrote, by name with `rm --`, never a wildcard. This covers a declined plan, a refused diff, a failed step, an audit-only run and a user stop. A plan or diff still waiting for an answer is not an end: the next agents read these files.
3. **Keep** every site file and any `.bak` copy the user accepted in Step 6: it is their backup.
4. Name each kept older file or `.bak`, and any file that could not be deleted, under `Decision:` with its full path, `du -sh` size and the reason. Delete it only after the user says yes.
