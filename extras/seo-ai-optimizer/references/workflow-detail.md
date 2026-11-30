# Workflow Detail & Templates

This reference provides detailed checklists, markdown templates, and granular implementation instructions for the SEO & AI Bot Optimizer workflow.

## Step 2: Audit — Manual Review Checklist

After running the automated audit script, manually review these items:

1. **Title/description quality** -- Are they compelling and keyword-relevant? (not just present)
2. **Structured data accuracy** -- Does JSON-LD match visible page content?
3. **Internal linking** -- Are pages reachable within 3 clicks? Descriptive anchors?
4. **Content depth** -- Sufficient E-E-A-T signals? Author bios? Source citations?
5. **Framework-specific config** -- Are SEO packages properly configured?
6. **Mobile readiness** -- Viewport configured? Touch targets adequate? No horizontal scrolling?
7. **About page** -- Does an About page say in plain words who the company is, what it does and for whom, and does it match the Organization JSON-LD? Rewording the copy is a recommendation to the user, not an implementer edit.

Consult `references/technical-seo.md` for the full checklist.

## Step 5: Plan — Improvement Plan Template

Use this template when presenting the prioritized improvement plan to the user:

```markdown
## Improvement Plan

### Priority 1: Critical Fixes
- [ ] [Fix description] -- [file(s) affected]
- [ ] ...

### Priority 2: Warnings
- [ ] [Fix description] -- [file(s) affected]
- [ ] ...

### Priority 3: Enhancements
- [ ] [Fix description] -- [file(s) affected]
- [ ] ...

### New Files to Create
- [ ] robots.txt with AI bot directives
- [ ] sitemap.xml (or install generation package)
- [ ] JSON-LD structured data

### Page Titles and Share Images (only for pages whose title or og:image the plan adds or rewrites; not repeated under Priority 1)
- [ ] [page] title: "[chosen]" ([N] chars, [checklist result]) — alternatives: "[alt 1]" ([N], [checklist result]), "[alt 2]" ([N], [checklist result])
- [ ] [template] title pattern: "[chosen pattern]" ([rendered length range on current pages], [checklist result]) — alternatives: "[alt 1]" ([checklist result]), "[alt 2]" ([checklist result]) (titles built from one pattern plus per-page data)
- [ ] [page] og:image: [site origin + served path of an existing screenshot; origin from the project, the run's public URL, or asked for], og:image:alt "[what it shows]" — or: capture [screen] first; tag left out until then

### Offered, User's Choice
- [ ] llms.txt (optional, for AI tools that read it; Google Search does not use it)

### Recommendations for You to Write (search-performance, ai-citations; never applied in Step 6)
- [ ] Answer "[question]" in the first lines of [page that already ranks]
- [ ] Improve [page at average position 8-15]: [what to add]
- [ ] Outreach note to [cited source]: [honest offer, connection disclosed]
```

Omit the last section when neither check had data. Each item names an existing page; merge
wordings of one question into one item, and never propose a page per query variation
(`references/search-performance.md`).

## Step 6: Implementation Details

### Safety First: Diff & Confirm Protocol

For every file modification, follow this safety protocol:
1. **Generate Diff:** Create a clear diff of the changes.
2. **Show Preview:** Present the diff or a detailed summary of changes to the user.
3. **Request Confirmation:** Ask for explicit approval for the specific file(s) before writing (e.g., "Apply these changes to `robots.txt`? [Y/n]").
4. **Backup (Optional but recommended):** Offer to create a `.bak` copy for high-risk files like `robots.txt`.

### Technical SEO Fixes
- Add/fix meta tags, title, description, viewport, charset, canonical, lang.
- For framework-specific implementation, consult `references/framework-configs.md`.

### robots.txt with AI Bot Directives
- Consult `references/ai-bot-guide.md` for the full list of AI crawlers.
- Ask the user to choose Option A (allow AI search, block training), Option B (allow everything) or their own rules from `references/ai-bot-guide.md`; no option is the default.
- Include sitemap reference: `Sitemap: https://example.com/sitemap.xml`.
- **Merge logic:** Do NOT overwrite existing `Allow`/`Disallow` rules. Append new directives to the end or merge intelligently.

### llms.txt Generation (only when the user opts in)
- Offer it as optional: some AI tools read it, Google Search does not (see "What llms.txt does not do" in `references/ai-bot-guide.md`). Skip this section unless the user chose it.
- Create based on site structure and content.
- Follow format in `references/ai-bot-guide.md`.
- Include H1 with site name, blockquote summary, H2 sections with key page links.

### Structured Data (JSON-LD)
- Add Organization schema on homepage.
- Add Article/BlogPosting on content pages.
- Add Product on e-commerce pages.
- Add BreadcrumbList for navigation.
- Consult `references/ai-bot-guide.md` for templates.

### OpenGraph & Twitter Cards
- Add `og:title`, `og:type`, `og:image`, `og:url`, `og:description`.
- Add `twitter:card`, `twitter:title`, `twitter:description`, `twitter:image`.
- Titles and share images follow `references/hooked-titles-and-media.md`: write only the title the user approved in Step 5, and point `og:image` / `twitter:image` only at a real screenshot that exists, as an absolute URL (site origin plus served path; the rendered tag is never relative, and a root-relative source path is fine only where the framework makes it absolute: Next.js `metadataBase`, Astro `site`, Hugo `baseURL`; never example.com), with `og:image:alt` / `twitter:image:alt`; with none, leave the tag out and report the capture to make.

### sitemap.xml
- Generate or install appropriate package for the framework.
- See `references/framework-configs.md` for framework-specific packages.

## Step 8: Agent-Readiness Handoff — Detail

### Why it is a separate skill, not more audit logic

Steps 1-7 read the **repository**. `website-agent-readiness` scans the **deployed site**
through `isitagentready.com`, so it sees what a static audit cannot: server-rendered
output, response headers, and whether `robots.txt` / `llms.txt` are actually served at
their URLs rather than merely committed.

The two skills point at each other deliberately and do not overlap:

| Skill | Input | Fixes code? |
|---|---|---|
| `seo-ai-optimizer` (this skill) | a repo checkout | yes — Steps 5-7 |
| `website-agent-readiness` | a live URL | no — it produces a plan and files issues |

Its description names this skill as a non-trigger for applying llms.txt/SEO fixes; that
boundary holds in this direction too. **Never** apply its recommendations inline from
Step 8.

### Preconditions

Both must hold, or the step is skipped with the reason stated:

1. The Step 6 changes are deployed and reachable at a public URL (a `localhost` URL cannot
   be scanned by a hosted service).
2. The user supplied that URL and approved the handoff.

The dependency preflight in SKILL.md runs before any mutation; a missing
`website-agent-readiness` skips Step 8 without failing Steps 1-7.

### Handoff and return path

```
/website-agent-readiness <live-url>
```

That skill runs its own four gated phases and writes `agent-ready-plan.md`. Do not re-run
its phases, re-implement its scan, or answer its approval gates on the user's behalf.

Findings it returns that belong in the codebase re-enter **this** skill at Step 5 as new
plan items, and go through the same Safety Protocol at Step 6. Findings that belong to
hosting or infrastructure stay in its plan and are reported, not fixed here.

### Verification

- PASS: `agent-ready-plan.md` exists and the 0-5 score is recorded in the final summary.
- REUSED (orchestrated run): `<evidence-dir>/agent-readiness/scan.json` existed, its score
  and `scannedAt` are recorded, and `/website-agent-readiness` was not invoked again.
- SKIPPED: the summary names which precondition was unmet.
- FAIL: the scan errored — report the error, do not retry silently, and leave Steps 1-7
  results intact.

## Auxiliary Information

### Error Handling
- **No HTML Files Found:** Inform user this skill is for web frontends. Exit gracefully.
- **Framework Config Not Found:** Warn and skip framework-specific optimizations. Proceed with generic HTML analysis.
- **Web Search Fails:** Fall back to embedded best practices in `references/`. Note that latest guidelines could not be fetched.
- **Large Codebase:** The audit script samples 50 representative files by default. Offer to increase with `--max-files N`.
- **Agent-readiness scan fails or the site is unreachable:** Report the error and mark Step 8 `FAIL`. Steps 1-7 results stand; never retry silently or fabricate a score.

### Expected Output

After a full run on a Next.js project, the audit report looks like:

```markdown
## SEO & AI Bot Audit Report

**Project:** my-saas-app
**Framework:** Next.js 14
**Files audited:** 24 / 24
**Date:** 2026-04-19

### Critical Issues (must fix)
1. [pages/about.tsx:1] Missing <title> tag
2. [pages/blog/[slug].tsx:14] Duplicate H1 — 2 H1 tags found

### Warnings (should fix)
1. [public/robots.txt] robots.txt blocks GPTBot from the whole site through `User-agent: GPTBot`. Is this block intentional?

### Project-Level Findings
- robots.txt: present; GPTBot blocked (intentional? ask the user), other checked crawlers allowed
- sitemap.xml: absent — install next-sitemap
- llms.txt: absent (optional; used by some AI tools, not by Google Search)
- Structured data: partial (homepage only)
```

After implementation, validation shows: `critical issues: 2 → 0`, `GPTBot block confirmed intentional`, `sitemap.xml generated`.

### Acceptance Criteria
- [ ] Audit report identifies the framework detected or explicitly states "generic HTML".
- [ ] Findings are grouped by severity (Critical / Warning / Info) and each cites the affected file path.
- [ ] User explicitly approved the improvement plan before any file was modified.
- [ ] Safety Protocol (Diff & Confirm) was followed for all file modifications.
- [ ] Post-implementation validation re-runs the audit script and shows the critical-issue count drop to 0, except crawler blocks the user confirmed intentional.
- [ ] `robots.txt` and `sitemap.xml` are present (or explicitly justified); each robots.txt block of a checked crawler is confirmed intentional by the user. `llms.txt` is offered, user's choice, and never required.
- [ ] Step 8 either records the live-site agent-readiness score and `agent-ready-plan.md`, records the reused orchestrator scan's score without re-scanning, or names the precondition that made it skip.
- [ ] `search-performance` and `ai-citations`: with supplied data, every listed row carries a recommendation for the user to write on an existing page, none creates a page per query variation, and none reached Step 6; without data, each reads `not covered` and names the export. Nothing queried Google or an assistant by script.
- [ ] Data-only run (no repo): the approval, Diff & Confirm, validation, file-presence and Step 8 items above are marked `n/a — no source repo`.
- [ ] Live-evidence-only orchestrated run (no repo): the approval, Diff & Confirm, validation and file-presence items above are marked `n/a — needs source repo`; every fix is listed as `needs source repo`, and files the manifest records as blocked are reported as "not tested".

### Edge Cases
- **robots.txt already exists with custom rules:** Merges AI bot directives without overwriting existing entries; shows diff before writing.
- **Conflicting canonical URLs:** Flags each conflict individually; does not auto-fix without user approval.
- **Large codebase (100+ pages):** Audits a representative 50-file sample; offers `--max-files N` flag to expand scope.
- **Repo has no deployed site (library, template, pre-launch):** Step 8 is skipped, not failed — say so and finish at Step 7.
- **Search Console export with no page column:** List the queries with page `not mapped` and name the query-and-page export; never guess which page ranks.
- **`website-agent-readiness` returns fixes this skill already applied:** Report the duplicate rather than re-applying it; the live scan may predate the deploy.
