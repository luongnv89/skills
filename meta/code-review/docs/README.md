<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Code Review

> One skill for reviewing and improving code — five modes behind a single entry point. It infers
> the mode from your request, or you pass an explicit `mode:`. Four modes are read-only; one
> (`cleanup`) writes code and only runs when you ask for it.

## Highlights

- Five modes behind one entry point: bug/security review, performance, clean-code audit, slop audit, slop cleanup
- Explicit `mode:` override, or the mode is inferred from your wording; ambiguous asks get a question
- Four modes never touch source files; `cleanup` runs only on explicit request and confirms first
- Every run ends with a result, the evidence behind it, what was not verified, and the next decision

## Modes

| Mode | Use when you want to... | Reads / writes | Output |
|---|---|---|---|
| **review** (default) | find bugs, security holes, quality issues in a diff/PR | read-only | prioritized findings report |
| **perf** | make code faster — bottlenecks, leaks, algorithmic waste | read-only | performance findings report |
| **clean** | audit readability/standards vs the bbv Clean Code cheat sheet | read-only | `CLEAN_CODE_AUDIT.md` |
| **slop** | know how much AI slop there is and what can go, before anything changes | read-only | `SLOP_AUDIT.md` |
| **cleanup** | actually refactor out AI slop, dead code, duplication, cruft | **writes code** | modified source files |

## When to Use

| Say this... | Mode |
|---|---|
| "Review this PR", "find bugs", "any security issues?" | review |
| "This is slow", "optimize this", "find the bottleneck" | perf |
| "Clean-code audit", "clean code review", "check this against clean code" | clean |
| "Slop audit", "how much of this is junk?" | slop |
| "Clean up the codebase", "remove the AI slop and dead code" | cleanup |
| "code-review mode:perf" (explicit override) | perf |
| "Review and optimize this" (two modes) | asks which mode to use |

## How It Works

```mermaid
graph TD
    A["Code request"] --> M{"Mode? (explicit param or inferred)"}
    M -->|review| R["Bug/security/quality review -> report"]
    M -->|perf| P["Performance analysis -> report"]
    M -->|clean| C["Clean Code audit -> CLEAN_CODE_AUDIT.md"]
    M -->|slop| L["Slop audit -> SLOP_AUDIT.md"]
    M -->|cleanup| U["Refactor out slop -> writes code (opt-in)"]
    R --> S["Result, evidence, uncertainty, decision"]
    P --> S
    C --> S
    L --> S
    U --> S
    style A fill:#4CAF50,color:#fff
    style U fill:#FF5722,color:#fff
    style S fill:#2196F3,color:#fff
```

The `cleanup` mode is the only one that modifies files; it never fires by weak inference and confirms before writing.

## Installation

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill code-review
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:skills/code-review
```

## Usage

```
/code-review              # infers the mode from your request
/code-review mode:perf    # force a specific mode
```

## Resources

| Path | Mode | Description |
|---|---|---|
| `references/review-mode.md` | review | Bug/security/quality review workflow (+ `agents/reviewer.md`, `file-reviewer.md`, `report-assembler.md`; `references/code-smells.md`, `subagent-architecture.md`) |
| `references/perf-mode.md` | perf | Performance analysis workflow (+ `references/language-checks.md`) |
| `references/clean-mode.md` | clean | Clean Code audit workflow (+ `clean-code-checklist.md`, `tdd-checklist.md`, `html-report-guide.md`) |
| `references/cleanup-mode.md` | cleanup | Slop-cleanup refactor workflow (+ the 8 cleaner agents in `agents/`) |

## Output

Depends on the mode: a findings report (`review`, `perf`), a `CLEAN_CODE_AUDIT.md` (`clean`), or
modified source files (`cleanup`).
