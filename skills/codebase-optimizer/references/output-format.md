# Output format

What the run prints in chat: a Step Completion Report after each step, then the final report. The file
the run writes follows `report-template.md`.

## Step Completion Reports

After each step, print:

```text
◆ Step N — [name]
··································································
  [Check]:            √ pass | × fail — [reason]
  Criteria:           √ N/M met
  Result:             PASS | FAIL | PARTIAL
```

`√` is pass, `×` is fail, `—` adds context. Use these check names:

| Step | Checks |
|---|---|
| 1 Preflight | `Git repo`, `Tree clean`, `Test command found`, `Line count recorded`, `Bug-fix candidates listed`, `Tools probed`, `Scope resolved`, `IMPOSSIBLE.md read` (when present) |
| 2 Approval gate | `Gate printed`, `Explicit approval`, `Installs approved` |
| 3 Baseline | `Repo synced`, `Suite green twice`, `Per-test outcomes recorded`, `Counts recorded`, `Golden outputs`, `Work branch created`, `Benchmark baseline` |
| 5 Task 2 Deletion | `Candidates listed`, `Each removal justified`, `Public surface intact`, `Lines before/after` |
| 5 Task 3 Property tests | `Candidates triaged`, `Tests written`, `Revert checks run`, `No existing test edited` |
| 5 Task 1 Speed | `Hotspots profiled`, `Allowed levers only`, `Golden outputs match`, `Per-change speedups recorded` |
| 5 Task 4 Invariants | `Sweep coverage recorded`, `Every invariant has a status`, `PROVED artifacts committed` |
| 6 Final verification | `Baseline tests pass at HEAD`, `Guard PASS`, `Surface PASS`, `Line counts`, `Benchmarks re-run`, `Proofs re-checked` |
| 7 Report | `Six sections in order`, `Summary reconciles`, `Blockers complete and tagged`, `IMPOSSIBLE.md appended`, `Scratch swept` (size freed) |

Step 4, the change loop, has no block of its own. Each task's block reports its loop results, such as
"12 committed, 3 reverted", adds a `What would it take` check when its target was missed, and names
any `THROTTLE` from `optimize_metrics.py ledger`.

## Final report fields

| Line | Must contain | Never |
|---|---|---|
| `Result:` | the status by the SKILL.md rules, how many targets were met, and the branch with its commit count | a status the rules do not produce |
| `Evidence:` | checks that ran and what they showed: suite runs and counts, the guard result, line counts, benchmark runs and the input-hash check, verifier exits, each task's revert rate from `optimize_metrics.py ledger`, the size the sweep freed, and each records folder that stays with its path, size and reason (`references/preflight.md` → *Cleanup*) | a check that did not run, or a claim with no command behind it |
| `Uncertainty:` | UNRESOLVED invariants, unverified reverts, noisy benchmarks, commits excluded by triage hint, out-of-scope targets, missing tools; inferences labeled `inferred` and assumptions labeled `assumed` | an estimate presented as a measurement |
| `Decision:` | the approval the user must give (merging or reviewing the branch; fixing a counterexample in a separate change), or `No approval needed.`; then `Next:` with the user's next action | an invented approval gate |

Nothing comes before `Result:` in the final message: the gate and step blocks were printed earlier
and are not repeated. So print the Step 6 and Step 7 blocks in a message of their own, before the
final one, and start the final message with `Result:`. After the four lines, print the report's Summary table and the report's path.
In `Uncertainty:`, prefix each assumption with `assumed:` and each inference with `inferred:`; a cause
you did not measure (machine load, network) is `inferred:`. Each of the four lines is one line, no bullets.

## Outcome to status

These examples apply the SKILL.md rules. If an example and the rules disagree, the rules win.

| Outcome | Status |
|---|---|
| Every in-scope task finished, Step 6 passed, every target met | `COMPLETE` |
| Every in-scope task finished, Step 6 passed, targets missed and listed in Blockers | `COMPLETE` |
| The user scoped the run to one target, and that task finished | `COMPLETE` |
| No verifier installed, so invariants without a counterexample are UNRESOLVED | `COMPLETE` |
| No profiler, so hotspots were timed by harness stages, as the Speed section states | `COMPLETE` |
| The user stopped the run during Task 1 | `PARTIAL` |
| No benchmarkable path, so Speed has no measured number | `PARTIAL` |
| A golden built as a missing check differs at `HEAD` (`references/ambition.md`), Step 6 passed | `PARTIAL` |
| The suite fails at the original SHA | `BLOCKED` |
| The two baseline suite runs differ | `BLOCKED` |
| Not a git repo, tracked changes present, or no runnable suite | `BLOCKED` |
| The user declined at the approval gate, or nobody could answer it | `BLOCKED` |
| Step 6 still fails after 3 rounds of reverts, or no commit is at fault | `BLOCKED` |

## Final report — understandable

Check the final report against these four criteria before printing it:

- [ ] **Main result is findable.** The first line is `Result:` with its status and the number of
      targets met. Nobody needs the log to learn the outcome.
- [ ] **Facts and assumptions are separated.** `Evidence:` names only checks that ran. Missing tools,
      unverified items and labeled assumptions are under `Uncertainty:`.
- [ ] **Claims are traceable.** Every number points to a command, a commit, a `path:line` or a report
      row. A passing task block does not stand in for Step 6.
- [ ] **Next decision is clear.** `Decision:` names the approval or says `No approval needed.`, and
      `Next:` names the user's next action.

Agent inspection checks that these are present. It cannot confirm that a person understood the
report: without a human reviewer's answer, record human understanding as unconfirmed.

## Format rule

The report is Markdown tables, as the strategy specifies, so it reads in any viewer and diffs cleanly.
If the user also asks for another format (HTML, CSV), write the Markdown report anyway and produce the
other one from the same numbers.
