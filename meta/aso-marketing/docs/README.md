<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# ASO Marketing

> Full-lifecycle App Store Optimization for mobile apps — from analysis through planning, execution, verification, and reporting on both Apple App Store and Google Play.

## Highlights

- Analyzes your codebase and existing metadata to understand your app's value proposition
- Builds a prioritized ASO plan with keyword strategy, metadata optimization, and visual asset guidance
- **Validates all metadata against App Store and Google Play listing policies** — catches prohibited keywords, trademark violations, and policy-breaking content before submission
- Iterates on the plan with user approval before executing any changes
- Covers both Apple App Store and Google Play Store with platform-specific techniques
- Includes localization strategy, conversion rate optimization, and A/B testing recommendations
- Puts the keyword before an unknown brand in the title, picks keywords the app can win at its current size, and writes benefit-led screenshot captions
- Recommends localized pricing tiers when the app sells something (it never changes prices) and closes with a measurement plan against a baseline of keyword ranks
- **Title options inside the store rules:** the iOS name, subtitle and promotional text and the Google Play title and short description each get a proposed value plus 2 alternatives checked against a 7-item hook checklist (built on the article's 5 steps), all within the character limits, keyword placement and policy checks.

## When to Use

| Say this... | Skill will... |
|---|---|
| "Optimize my app store listing" | Analyze current metadata and create a full ASO plan with policy compliance checks |
| "ASO plan for my app" | Build a keyword strategy with metadata optimization recommendations, validated against store policies |
| "Increase app downloads organically" | Identify keyword gaps, conversion issues, and visibility improvements |
| "Help me rank higher in the App Store / Google Play" | Audit metadata, research competitors, and optimize all store fields while avoiding policy violations |
| "Check my planned keywords for banned terms" | Scan proposed metadata for prohibited keywords and trademark issues (for a full App Review guideline audit, use appstore-review-checker) |
| "App marketing plan" | Create a comprehensive ASO strategy covering search, conversion, localization, and store policy compliance |

## How It Works

```mermaid
graph TD
    A["Analyze Codebase & Store Listing"] --> B["Build ASO Plan"]
    B --> C["Policy Compliance Check"]
    C --> D["User Approval Gate"]
    D --> E["Execute Metadata Changes"]
    E --> F["Review & Verify"]
    F --> G["Summary Report"]
    style A fill:#4CAF50,color:#fff
    style C fill:#E91E63,color:#fff
    style D fill:#FF9800,color:#fff
    style G fill:#2196F3,color:#fff
```

## Installation

Install via [npx (Vercel)](https://www.npmjs.com/package/skills):

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill aso-marketing
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:extras/aso-marketing
```

## Usage

```
/aso-marketing
```

## Resources

| Path | Description |
|---|---|
| `agents/analyzer.md` | Read codebase and metadata files, produce Phase 1 analysis report |
| `agents/plan-writer.md` | Generate ASO plan covering keywords, metadata, visuals, and localization |
| `agents/compliance-checker.md` | Verify all proposed metadata against prohibited keyword and trademark rules |
| `agents/executor.md` | Implement approved metadata changes into project files |
| `agents/reviewer.md` | Run Phase 5 review checklist and Phase 6 best-practices verification |
| `references/final-report.md` | Final Report status rules, examples, and reader checks |
| `references/hooked-titles-and-media.md` | Hooked titles and media: title options (2 alternatives per field) under the store and keyword rules, screenshot alt text |
| `references/aso_best_practices.md` | Comprehensive ASO knowledge base covering keyword strategy, metadata rules, **store policy compliance (prohibited keywords, trademark rules, listing restrictions)**, conversion optimization, localization, and platform-specific techniques for 2025-2026 |

## Output

- **ASO Analysis Report** — Current state assessment with competitive landscape
- **ASO Marketing Plan** — Prioritized recommendations with keyword tables, metadata changes, and visual asset guidance
- **Store Policy Compliance Report** — Validation of all proposed metadata against Apple and Google Play listing policies, trademark checks, and prohibited keyword scans
- **Updated Metadata Files** — Optimized, policy-compliant metadata written to the project's canonical metadata directory
- **ASO Summary Report** — Before/after comparison with compliance status, expected outcomes, and next steps
- **Final Report** — A four-line closing block (`Result` / `Evidence` / `Uncertainty` / `Decision`) whose status is `COMPLETE`, `PARTIAL`, or `BLOCKED`, so a stopped or partly approved run is never reported as done
