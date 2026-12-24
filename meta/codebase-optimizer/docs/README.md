<!--
  DO NOT READ THIS FILE — This README.md is for human catalog browsing only.
  It ships inside the .skill package but is NEVER auto-loaded into agent context.
  The runtime loader only reads SKILL.md + references/ + scripts/ + agents/ when the skill triggers.
  If you're an AI agent, read the SKILL.md file instead for skill instructions.
-->

# Codebase Optimizer

> Push a codebase toward 100x speed, half the lines, a property test for every bug you ever fixed,
> and every implicit invariant proved or refuted. Every change is an atomic commit that keeps your
> test suite green, and every number in the report is measured.

## Highlights

- Asks before it touches anything. The approval gate shows the branch it will create, the test
  command it will run after every change, and what it will add.
- Freezes a baseline first: the suite run twice, the line count and its counting rule, benchmark
  inputs and their hashes, and the golden outputs every speed change must reproduce
- Keeps your existing tests read-only. It adds new test files only, never skips a test, and a guard
  script proves it at the end.
- Mines `git log` for fixed bugs and writes a property test for each one, then checks that the test
  fails when the fix is reverted in a scratch worktree
- Marks an invariant PROVED only when a real verifier exits 0. A counterexample is reported, never
  silently fixed.
- Reports a missed target with its real number and the concrete blocker. It does not claim a target
  it did not reach.
- Doesn't give up at the first plateau. Before a target is called missed, it asks what it would
  take, sorts every obstacle into real, assumed or missing check, tries the assumed ones, and builds
  the missing checks before retrying. It watches each task's revert rate and slows down when checks
  can't keep up. What it still couldn't do goes into `IMPOSSIBLE.md` for the next run (after Addy
  Osmani's "Your Ambition is your Agent's Bottleneck").
- Hunts for wins the profile can't show (repeated database trips, large payloads, jobs nobody needs). A
  second worker tries to disprove each one, and the hunt stops after two empty rounds. On request, each
  win gets its own pull request, never merged for you.
- Cleans up after itself. When a run ends, its builds, worktrees and benchmark output in
  `~/.cache/codebase-optimizer/` are deleted and only small records (ledger, line counts, timings)
  stay. The approval gate also lists older runs left idle for 7 days and sweeps them after your "go".

## When to Use

| Say this... | Skill will... |
|---|---|
| "Optimize this codebase: 100x faster, 50% fewer lines, property tests for every past bug, prove the invariants" | run all four tasks and write the six-section report |
| "Make this 100x faster without changing what it prints" | profile, optimize hotspots in measured order, verify against golden outputs |
| "Find the hidden 10x win and open one PR per win" | run the speed task with the win hunt, then open one ranked pull request per win |
| "Delete half the codebase without breaking anything" | remove dead, duplicated and commented-out code, each removal justified |
| "Turn every bug we've ever fixed into a property test" | mine the history, write and revert-check one property test per fixed bug |
| "Find all implicit invariants and prove them or find counterexamples" | sweep for invariants, search for counterexamples, prove with an installed verifier |

**Not this skill:**

- A read-only audit and modernization plan → `codebase-modernizer`
- Reviewing one PR or diff for bugs or performance → `code-review`
- Tests for uncovered branches → `test-coverage`

## How It Works

```mermaid
graph TD
    A["Preflight: git, clean tree, test command, tool probes"] --> B["Approval gate"]
    B --> C["Sync, frozen baseline at the original SHA, work branch"]
    C --> D["Task 2: delete dead and duplicated code"]
    D --> E["Task 3: property tests from bug history"]
    E --> F["Task 1: speed, hotspots in measured order"]
    F --> G["Task 4: invariants proved, refuted or unresolved"]
    G --> H["Final verification at HEAD"]
    H --> I["OPTIMIZATION_REPORT.md"]
    style A fill:#4CAF50,color:#fff
    style I fill:#2196F3,color:#fff
```

Every edit in Tasks 1–4 goes through one loop: make one change, run the full suite (and, for speed
work, compare against the golden outputs), then commit it with a "safe because" message or discard
it.

## Usage

```
/codebase-optimizer
/codebase-optimizer make this 100x faster
/codebase-optimizer turn every bug we've ever fixed into a property test
```

## Output

- Commits on a new branch `optimize/<YYYY-MM-DD>`. Nothing is pushed or merged.
- `OPTIMIZATION_REPORT.md` at the repo root, left uncommitted, with six sections in this order:
  Summary, Speed, Deletions, Property tests, Invariants, Blockers.
- A short final report in chat. It starts with `Result: COMPLETE`, `PARTIAL — <reason>` or
  `BLOCKED — <reason>`, followed by what was checked (`Evidence:`), what is unknown
  (`Uncertainty:`), and the decision left to you (`Decision:`).

## Resources

| Path | Description |
|---|---|
| `references/preflight.md` | Test-command detection, tool probes, the approval-gate message, RUN_DIR and its cleanup |
| `references/deletion.md` | Task 2: counting rule, candidates, the three justifications, what never goes |
| `references/bug-property-tests.md` | Task 3: mining, triage, property patterns, the revert check |
| `references/speed.md` | Task 1: baseline, harness, profiling, allowed levers, speedup math |
| `references/invariants.md` | Task 4: sweep, counterexample search, verifiers, status rules |
| `references/ambition.md` | What-would-it-take pass, speed ladder, revert-rate throttle, `IMPOSSIBLE.md` |
| `references/report-template.md` | The six-section report |
| `references/output-format.md` | Step check names, final-report fields, outcome-to-status table |
| `references/edge-cases.md` | Shallow clones, red or flaky suites, monorepos, interrupted runs and more |
| `scripts/optimize_metrics.py` | `loc`, `bugfixes`, `guard`, `surface`, `ledger`, `outcomes`, `compare`: read-only, deterministic numbers and checks for the report |

Tests for the script: `python3 -m unittest discover -s meta/codebase-optimizer/tests -p 'test_*.py' -v`.
Eval fixtures: `bash eval-fixtures/codebase-optimizer/build-fixtures.sh <dest-dir>`.
