# Menu, step reports and final report

## Step Completion Reports

Print one after Steps 1, 2, 3 and 5:

```
◆ <Step name> (step <N> of 5 — <context>)
··································································
  <Check>:            √ pass
  <Check>:            × fail — <reason>
  ____________________________
  Result:             PASS | FAIL | PARTIAL
```

| Step | Checks |
|---|---|
| 1 Survey | `Layers surveyed` (7/7), `Evidence cited` (each status names its survey values), `Skills resolved` (n/7 with a path or `lease`), `Read-only` (`git status --porcelain` unchanged) |
| 2 Menu | `Menu printed`, `Reply parsed` (the selection and the `commit` switch, or `none`) |
| 3 Prepare | `Sync` (commits pulled, or skipped and why), `Run branch` (created, or stayed on which branch), `Run folder` (its path), `Pre-run snapshot` (uncommitted paths) |
| 5 Report | `Survey repeated`, `Layers ready` (before → after), `Leases released` (or none acquired) |

## Menu

Open the message that carries the menu with one summary line, before the Step 1 report: how many layers are ready among those that are not `n/a`, and which are recommended. For example: `Not ready yet: 0 of 7 layers ready; 1 2 3 4 5 6 7 recommended.`

Example for a half set-up Python repo on `main` with no remote:

```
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
Commits:  off: nothing is committed, test-coverage's tests included, and later steps treat earlier steps' files as uncommitted work. With `commit`, each finished step is committed on the run branch (never pushed).
Approvals: each skill then runs as if you had invoked it, with its own plan, diff or merge questions.
Open source: the survey cannot see whether the repo is private. oss-ready asks before adding community files when gh reports it private.
Survey:   file and git checks only; nothing was run, so `ready` means the files are in place, not that they work.
Reply:    ok (= 1 2 3 4 5 6 7) · all · numbers (e.g. 1 4) · none — add `commit` to commit each step
```

Rules for the menu:

- One row per layer, in run order. A layer without a number shows `–` in the first column and the reason (the `n/a` rule, or `Missing skill: <skill> — install: …`) in the Evidence column.
- `Rec` shows `✓` for each recommended layer (`survey.md` → *Recommendation rules*). The `ok` line spells out the recommended numbers, or says `ok (= none: every layer is ready)`.
- With a request that named layers, `ok` stands for those layers instead, and the line says so.
- `Branch` names the starting branch, the run branch Step 3 will create (`git.md` → *Run branch*), and the sync: one pull of the starting branch, or why there is none (no `origin`, no upstream). It always says the run branch has no copy on origin and that the reply approves every skill skipping its own sync. When `behind` is above 0, add "N commits behind its upstream: the sync pulls them before step 1".
- Add `Open source: the survey cannot see whether the repo is private. oss-ready asks before adding community files when gh reports it private` when layer 6 is recommended.
- Add `Uncommitted: <n> paths stay out of every commit` when `dirty` is above 0, `Monorepo: the survey read the toplevel only` when `monorepo=yes`, and `Hooks: <manager> stays the hook manager` when `hook_manager` is `husky` or `lefthook`.
- A request that rules out changes ("don't change anything"): print the menu without the Reply line, then end `NO CHANGE`.
- Without a user to answer, print the menu, then four lines: `Result: PARTIAL — no selection (no user to answer). Nothing was written. Recommended: <numbers or none>.`, `Evidence: the survey at <sha>` with the values behind each status, `Uncertainty: the survey ran nothing` plus any report it read that may be out of date, and `Decision: reply to the menu (ok, all, numbers or none) in a session where you can answer.`

## Step report

Print one per selected layer, after its skill's final report:

```
◆ Step 2 of 4 — Static analysis (code-analysis-setup)
··································································
  Skill result:    √ COMPLETE
  Step files:      √ 3 — .pre-commit-config.yaml, .github/workflows/code-analysis.yml, .gitleaks.toml
  Step commit:     √ 4f1c2aa ci: add static analysis (SAST, secrets, deps)
  ____________________________
  Result:          PASS
```

- `Result`: the skill's `COMPLETE` → `PASS`; `PARTIAL` → `PARTIAL`; `BLOCKED`, `SKIPPED` or stopped → `FAIL`.
- `Step commit`: the commit, `— off`, `— no files`, `— made by the skill: <sha>`, `— skipped: step stopped`, or `× hook <id> failed: left uncommitted`.
- Add `Touched uncommitted work: <paths>` when `touched-<k>.txt` is not empty, `Vanished: <paths>` for `vanished-<k>.txt` paths the skill did not commit, and `× New stash: <n>` when the stash count grew.

## Final report

Main result first, then the table, then the four contract lines:

```
Result: PARTIAL — 4 of 7 layers ready (was 0). 4 steps ran on chore/automation-ready-20261202: 3 COMPLETE, 1 PARTIAL.

 Layer                 Before   After    Step
 1 Quality gates       partial  ready    COMPLETE · 9a1b2c3 ci: add pre-commit hooks and CI quality gates
 2 Static analysis     partial  ready    COMPLETE · 4f1c2aa ci: add static analysis (SAST, secrets, deps)
 3 Verify harness      missing  ready    PARTIAL (F7 flaky in 3 runs) · 77d0e1f test: add verify skill and feature map
 4 Agent instructions  partial  ready    COMPLETE · c3d4e5f docs: add AGENTS.md agent instructions
 5 Tests               partial  partial  not selected
 6 Open-source files   partial  partial  not selected
 7 IDD config          missing  missing  not selected

Evidence:    each step's own final report above, and the second survey at c3d4e5f.
Uncertainty: the new CI workflows have not run on GitHub yet; layer 5 coverage was not measured in this run.
Decision:    No approval needed. Next: review the 4 commits, then push chore/automation-ready-20261202 and open a pull request.
```

- `Result`: `COMPLETE` when every selected step ended `COMPLETE`. `PARTIAL` when a step ended `PARTIAL`, `SKIPPED` or `BLOCKED`, a stop left steps unrun, or no user answered the menu. `BLOCKED` when Step 1 or the sync stopped the run before any step. `NO CHANGE` after the reply `none`.
- Count ready layers among the layers that are not `n/a`: "3 of 4 layers ready (was 1; layer 3 is n/a)".
- `Evidence` cites the second survey's values for every layer whose status changed. A file that exists is not proof that a tool runs: name what the step's skill actually ran. Where the survey cannot read a value the skill measured (coverage `none` because `test-coverage` cleaned up its files, or `unparsed`), the skill's number decides the layer's status: cite it, labeled as reported by the skill (`survey.md` → *Coverage after a layer 5 step*).
- `Uncertainty` names what no step checked: CI that has not run on its host, coverage not measured again, a `stale` heuristic, a skill result of `PARTIAL`. Label inferences as inferred.
- `Decision` with `commit` off lists the drafted step commits (`git.md` → *With `commit` off*) and asks for `commit`. Otherwise it says `No approval needed` and names the user's next action, such as reviewing the run branch, pushing it and opening a pull request. The run never pushes. In both cases it also names each run folder the clean-up kept or listed, with its size (`git.md` → *Clean-up*).
