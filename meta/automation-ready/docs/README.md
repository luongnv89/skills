<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Automation Ready

> Check how ready a repo is for agent automation, pick what to fix from a menu built from its current state, and let the right setup skills do the work in the right order.

Version: 1.3.0

## Installation

Install via [npx (Vercel)](https://www.npmjs.com/package/skills):

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill automation-ready
```

Or via [agent-skill-manager (asm)](https://www.npmjs.com/package/agent-skill-manager):

```bash
asm install github:luongnv89/skills:skills/automation-ready
```

It runs six other skills from this catalog, so install them too: devops-pipeline, code-analysis-setup, verify-setup, agent-config, test-coverage and oss-ready. The seventh, init-idd, comes from the IDD repo: `asm install github:luongnv89/idd:skills/init-idd -p claude --yes`. With `asm` on your PATH, a missing one is fetched only when its step runs.

## Usage

Run it at the root of a repository, at any point in its life:

```
/automation-ready
```

It surveys the repo without changing anything and prints one menu:

```text
◆ automation-ready menu — inventory at 46b805e (main)
··································································
 #  Layer               Status   Evidence                                                        Skill                Rec
 1  Quality gates       partial  .pre-commit-config.yaml, not installed; no CI                   devops-pipeline      ✓
 2  Static analysis     partial  lint yes · SAST no · secrets no · deps no                       code-analysis-setup  ✓
 3  Verify harness      missing  no verify skill; CLI entry (pyproject.toml)                     verify-setup         ✓
 4  Agent instructions  partial  CLAUDE.md, no AGENTS.md                                         agent-config         ✓
 5  Tests               partial  1 test file; coverage 61.9% < 80 (coverage.xml)                 test-coverage        ✓
 6  Open-source files   partial  LICENSE; no README, CONTRIBUTING, conduct, security, templates  oss-ready            ✓
 7  IDD config          missing  no .idd.yml                                                     init-idd             ✓
Branch:   main → new local branch chore/automation-ready-20261202 (no copy on origin). No origin, so nothing is pulled, and your reply approves every skill skipping its own sync.
Commits:  off: nothing is committed, test-coverage's tests included. With `commit`, each finished step is committed on the run branch (never pushed).
Approvals: each skill then runs as if you had invoked it, with its own plan, diff or merge questions.
Open source: the survey cannot see whether the repo is private. oss-ready asks before adding community files when gh reports it private.
Survey:   file and git checks only; nothing was run, so `ready` means the files are in place, not that they work.
Reply:    ok (= 1 2 3 4 5 6 7) · all · numbers (e.g. 1 4) · none — add `commit` to commit each step
```

Reply `ok commit` to run the recommended steps and commit each one, `1 4` to run only hooks/CI and AGENTS.md, or `none` to stop with the report.

## Highlights

- **History audit:** ask "where were my agents slow or short of RAM?" and it reads your past Claude Code sessions in this repo instead of running the menu. It ranks the wins by size and risk, builds only the ones you pick, and can turn recurring failures into evals. The summary script prints counts, times and references, never a command or a message.
- **Proposals from the repo as it is now:** a read-only survey rates seven layers `missing`, `partial`, `stale`, `ready` or `n/a`, with the files and counts behind each rating. Run it again later and it proposes only what has drifted, such as an AGENTS.md older than the last CI change
- **You pick, then each skill still asks:** the menu only selects steps. Each skill then runs as if you had invoked it, with its own plan, diff or merge questions
- **Dependency order:** hooks and CI first, then static analysis merged into them, then the verify skill that reads those commands, then AGENTS.md documenting all of it, then tests committed through the new hooks, then the open-source files and the IDD config, which read what the earlier steps set up
- **Safe with your work in progress:** the run works on a new local `chore/automation-ready-<date>` branch. Snapshots keep your uncommitted files out of every step commit and report any stash a step leaves behind. It never pushes, merges or skips a hook
- **Before → after:** the run surveys again at the end and reports each layer's change, with the evidence, what is still unchecked, and your next decision

## When to Use

| Say this... | Skill will... |
|---|---|
| "Make this repo ready for automation" | Survey, show the menu, run the steps you pick in order, report before → after |
| "How ready is this codebase for agents? Don't change anything." | Survey and show the menu, then stop with no change |
| "Set up hooks and tests so agents can work here" | Preselect those two layers in the menu and wait for your reply |

Not for: one setup on its own (run that skill directly), or a website's agent readiness (`website-agent-readiness`).

## How It Works

```mermaid
graph TD
    A["Survey seven layers, read-only"] --> B["Menu: status, evidence, recommended set"]
    B --> C{"Reply"}
    C -->|none / no user| G["Report, nothing changed"]
    C -->|selection| D["Sync once, run branch, snapshot"]
    D --> E["Run each picked skill in order; each asks for its own approval"]
    E --> F["Optional step commit, step report"]
    F --> E
    F --> H["Survey again, before → after report"]
    G --> H
    style A fill:#4CAF50,color:#fff
    style H fill:#2196F3,color:#fff
```

## Resources

| Path | Description |
|---|---|
| `references/survey.md` | The read-only survey block, status rules, recommendation rules and edge cases |
| `references/handoff.md` | The request and context lines each skill gets, and what each skill asks or commits on its own |
| `references/git.md` | Repo sync, run branch, snapshots, step files and step commits |
| `references/menu-and-report.md` | Step Completion Reports, the menu, step reports and the final report |

## Output

- A menu with every layer's status and evidence, and, after your reply, the selected skills' own outputs (hook and CI config, analyzers, a verify skill, AGENTS.md, tests, open-source community files, `.idd.yml`)
- With `commit`, one local Conventional Commit per finished step on the run branch (test-coverage commits its own tests); without it, nothing is committed and the report drafts the commits
- A final report: before → after per layer, the step ledger, then Result, Evidence, Uncertainty and Decision
- Nothing pushed, merged or opened as a pull request
