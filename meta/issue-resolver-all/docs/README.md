<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It lives outside the skill folder and is never installed or loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Issue Resolver All

> Clear a repository's open GitHub issues, or a list of them, with a Rex agent fleet: triage once, split them into dependency waves, and run parallel auto-pilot sessions wave by wave.

Version: 1.2.0

## Highlights

- Starts with `issue-triage`, then turns its result into **waves** (dependency levels) and **sessions** (issues that can run in parallel without touching the same file).
- Runs each session as its own `auto-pilot --issues …` worker in a Rex column, through `rex-agent`.
- Gives every session its own reusable clone (`../<repo>-sessions/slot-N`), because auto-pilot holds one run lock and one base branch per checkout.
- Merges in `balanced` mode. A pull request that auto-pilot leaves open only for CI status, a sensitive change, or a moved base branch is merged by the worker once local tests pass on the commit that merges.
- Takes every outcome from live GitHub reads, never from a worker's reply.
- Leaves out issues that carry a label auto-pilot skips (a claim such as `agent:working`), that triage marks `unclear` or `maybe-fixed`, or that depend on one of those, and says why. `--include N` brings an `unclear` or `maybe-fixed` issue back.
- `--issues 12,15,20` limits the run to the issues you list. Triage still reads the whole backlog, so the waves follow the order among the listed issues. A listed issue that triage orders after an open issue outside the list still runs, and the plan and the final report name it.
- `--dry-run` prints the plan and starts nothing.

**Don't use for:** one issue (`issue-resolver`), one sequential loop (`auto-pilot`), or triage only (`issue-triage`).

## Read this before the first run

This skill merges pull requests into your default branch **past two of auto-pilot's own gates**:

| auto-pilot leaves a pull request open when… | This skill, by default | Turn it off with |
|---|---|---|
| CI is failing, pending or missing, after a clean review | merges if local tests pass | `--require-ci` |
| the change is classified sensitive | merges if local tests pass | `--hold-sensitive` |
| the base branch moved under it | updates the branch, re-tests, merges | — |

`--strict` turns all three off. It never merges a pull request with unresolved review findings, failed or missing local tests, a merge conflict, a requested change, an unmerged dependency, an open ask or a critical label. Policy merges run one at a time across the fleet, each on a head that contains the latest base branch. The launch banner shows the policy in force and asks once before the first worker starts.

**CI is only ignored when auto-pilot's review does not check it.** With `review.check_ci: true` (the default) the review reports a red or pending check as a finding, spends fix cycles on it, and leaves the pull request open; no policy merge follows. Set `review.check_ci: false` in `.idd.yml` on your default branch to have CI ignored. The launch banner warns you when this applies; the skill never edits the config.

A resolve that auto-pilot's sensitive-change gate stops opens no pull request, so "accept sensitive changes" cannot reach it: re-run that issue with `/issue-resolver N` yourself.

Workers inherit the launching agent's permission settings through `rex-agent`, bypass flags included.

## When to Use

| Say this... | Skill will... |
|---|---|
| `/issue-resolver-all` | Triage, plan the waves, ask once, then run every wave and report |
| `/issue-resolver-all --dry-run` | Triage and print the wave plan; no worker, no clone, no merge |
| `/issue-resolver-all --issues 12,15,20` | Plan and run only those issues, in dependency waves |
| "Resolve #12, #15 and #20 in parallel waves" | The same run as `--issues 12,15,20` |
| `/issue-resolver-all --max-sessions 2 --require-ci` | Run two sessions per wave and keep CI as a merge requirement |
| "Clear the whole issue backlog with a rex fleet" | The same run as the bare command |

## How It Works

```mermaid
graph TD
    A["Preflight: git, gh, Rex, asm deps"] --> B["issue-triage update"]
    B --> C["waves.py: waves and sessions"]
    C --> D{"--dry-run?"}
    D -- yes --> R["Final report: PLAN ONLY"]
    D -- no --> E["Launch gate: merge mode, policy, ask once"]
    E --> F["Wave k: live gate on GitHub"]
    F --> G["One slot clone and one Rex worker per session"]
    G --> H["Each worker: auto-pilot --issues, then merge policy"]
    H --> I["Verify every issue on GitHub; close settled workers"]
    I --> F
    I --> R2["Final report: Result, Evidence, Issues, Uncertainty, Decision"]
    style A fill:#4CAF50,color:#fff
    style R2 fill:#2196F3,color:#fff
```

## Usage

```
/issue-resolver-all [--dry-run] [--issues N,…] [--max-sessions N] [--waves K]
                    [--session-minutes M] [--include N,…] [--require-ci] [--hold-sensitive] [--strict] [--yes]
```

Requires `git`, `gh` (authenticated, with merge permission), `python3`, `asm`, and for a run a Rex terminal. Depends on the `rex-agent`, `issue-triage` and `auto-pilot` skills, acquired with `asm deps` at the start and released at the end.

## Resources

| Path | Description |
|---|---|
| `scripts/waves.py` | Builds the wave and session plan from `.idd/triage.json`, and gates one wave on the issues that are closed now |
| `references/wave-loop.md` | The seven sub-steps of one wave |
| `references/merge-policy.md` | The policy-merge rule each worker applies |
| `references/worker-prompt.md` | The session prompt and the result-file format |
| `references/session-slots.md` | Creating, refreshing and skipping slot clones |
| `references/output-format.md` | Launch banner, step reports, final report |
| `references/edge-cases.md` | Situation → response table and stop blocks |

## Output

A wave plan, one Step Completion Report per wave, and a final report whose first line is the result (`COMPLETE`, `PARTIAL`, `BLOCKED`, `PLAN ONLY` or `CANCELLED`), followed by the evidence, one row per issue, what no check covered, and the next action. Run files (plan, prompts, worker results, ledger) are kept in `../<repo>-sessions/runs/<run id>/`. Slot clones are reused and never deleted by the skill; the final report gives the folder's size and lists old run folders, which are deleted only if you say yes.
