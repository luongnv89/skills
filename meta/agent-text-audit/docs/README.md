<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Agent Text Audit

> Find out which of your agent instructions earn their place: turn the rules a machine can check into lints and tests, delete the prose that only restates code, and let a blinded ablation decide what happens to the rest.

Version: 1.1.0

## Installation

Install via [npx (Vercel)](https://www.npmjs.com/package/skills):

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill agent-text-audit
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:skills/agent-text-audit
```

## Highlights

- **Inventory with sizes.** Every AGENTS.md, CLAUDE.md, rule file, skill and architecture doc, with its bytes and whether it loads on every run, and every claim in it sorted as restating code, mechanically enforceable, or a judgment call.
- **Checks before deletions.** An enforceable claim becomes a lint rule, a type, or a test. Its prose is deleted only after the new check fails on a planted violation and passes on the clean tree.
- **A rule written down before any run.** You approve one or two real tasks, a rubric, probe commands and a prune rule (by default: drop the larger text set unless it scores at least 2 of 10 points higher). The registration is hashed, and scoring refuses a changed one.
- **Blinded, isolated runs.** A preflight first shows that the agent CLI loads your root instructions and nothing from outside the run copy. Three fresh runs each of the full text, the domain-only text and a minimal root file work in single-commit copies of the repo. Their transcripts are checked for leaks, and a different model grades the diffs without knowing which run is which.
- **Nothing deleted without a yes.** The scorecard lists what failed your rule, the files no run opened, and where extra text helped or hurt. Every deletion is listed and confirmed, on a local branch, and never pushed without asking.

## When to Use

| Say this... | Skill will... |
|---|---|
| "Audit our agent docs, inventory only." | List every instruction file with its size and classify each claim, changing nothing |
| "Turn the rules in AGENTS.md into lints and tests, then delete the dead prose." | Run through the prune phase on a local branch |
| "Which of our docs and skills does the agent never open?" | Measure only: inventory, ablation and scorecard, with no file changed |
| "Prove what earns its context window and delete the rest." | Run the full audit |

## When not to use

- Add, edit or prune one AGENTS.md or CLAUDE.md: use `agent-config`.
- Audit code comments: use `comment-audit`.
- Evaluate or improve one skill: use `skill-creator`.
- Set up a linter or CI from nothing: use `code-analysis-setup` or `devops-pipeline`.
- Tidy a working tree and branches: use `cleanup-project`.

## Usage

```text
/agent-text-audit
/agent-text-audit -- inventory only
/agent-text-audit -- through prune
/agent-text-audit -- measure only: which docs does the agent never open?
/agent-text-audit -- full audit with the ablation
```

These are prompt examples, not CLI flags.

## How It Works

```mermaid
graph TD
    A[Inventory every instruction file and classify each claim] --> B[Write and prove a check for each enforceable claim]
    B --> C[Delete restated and enforced prose after you approve the diff]
    C --> D[Register tasks, conditions and the prune rule; confirm the run count]
    D --> E[Run 3 isolated replicates per condition and audit the transcripts]
    E --> F[Blind the diffs, grade with a second model and probe tests]
    F --> G[Scorecard: delete what fails the rule after you confirm]
    style A fill:#4CAF50,color:#fff
    style G fill:#2196F3,color:#fff
```

You pick the mode. Inventory only stops after the first box. Through prune stops after the third. Measure only skips the two prune boxes and stops at the scorecard without deleting anything.

The ablation costs real agent runs: 1 task × 3 conditions × 3 replicates is 9 runs plus a judge pass. The skill shows that count and waits for your yes.

## Requirements

- A git repository and `python3` 3.8 or later (standard library only).
- A clean working tree for every mode except inventory only.
- For the ablation: a headless agent CLI that saves a tool-call transcript, such as `claude -p`, and a second model for the judge. Without them the audit stops after the prune phase and says so. The leak audit reads Claude Code's stream-json transcripts; with another CLI it reports the runs as unverified and deletes nothing on them.

## Resources

| Path | Description |
|---|---|
| `references/ablation.md` | Registering tasks, conditions and the prune rule; building, launching, auditing and judging the runs |
| `references/report-format.md` | Step blocks, check names, PARTIAL wording and report fields |
| `scripts/agent_text_audit.py` | `inventory`, `conditions`, `opens`, `probe`, `blind` and `score`; writes only under the work directory |
| `tests/` | Unit tests for the script (`python3 -m unittest discover -s meta/agent-text-audit/tests -p 'test_*.py'`) |
| `evals/` | Trigger and behaviour cases; their fixture repos come from `eval-fixtures/agent-text-audit/build-fixtures.sh` |

## Output

A report whose first line is `Result: PASS | PARTIAL — <reason> | BLOCKED — <stop point>`, followed by `Verified:`, `Unverified:` and `Next:`, then the mode, the bytes before and after, the claim counts, the ablation verdict, the files deleted by the rule and the files no run opened. The claim ledger, the registration, the run copies, the transcripts and `scorecard.md` stay in a work directory outside the repository (by default `/Users/Shared/agent-text-audit/<repo>-<date>/` on macOS and `~/.cache/agent-text-audit/<repo>-<date>/` elsewhere; the preflight moves it when an instruction file in a parent directory would leak into the runs). Checks and deletions are commits on a local `chore/agent-text-audit-<date>` branch.
