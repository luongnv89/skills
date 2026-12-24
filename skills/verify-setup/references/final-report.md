# Plan, Step Reports and Final Report

## Plan

Step 3 prints one plan per run and waits for the user's reply. It is a dry run: nothing has been written, installed or started.

```text
◆ verify-setup plan for <repo> at <base SHA>
App: web app (Next.js) · root: . · verify skill: verify
Sync (after approval):
  S1 stash the dirty tree, git pull --rebase origin main, pop the stash
Write:
  W1 .claude/skills/verify/SKILL.md (new)
  W2 .claude/skills/verify/feature-map.md (new, 9 features)
  W3 .agents/skills/verify/SKILL.md and feature-map.md (identical copies)
  W4 .verify/.gitignore (holds *)
Run (3 times in Step 5):
  R1 npm run build               package.json:8         writes .next/
  R2 npm run dev                 package.json:7         port 3000
  R3 curl -fsS localhost:3000/api/health  src/app/api/health/route.ts:3
  Harness (covered by this approval): mkdir, setsid or set -m, curl, kill, lsof/ss, git rev-parse/git status
Mutating rows (run against the test database from compose.test.yaml:3):
  F6 POST /api/todos creates a todo
Install (each default No):
  I1 npm ci into node_modules/ (cache in .verify/cache) — needed for R2
  I2 npm i --no-save playwright into node_modules/ (package.json and the lockfile unchanged), then npx playwright install chromium into .verify/cache/ms-playwright (PLAYWRIGHT_BROWSERS_PATH) — no browser tool found; without it F3, F5 stay UNVERIFIED
Pointer:
  P1 AGENTS.md +1 line: "- Before committing, follow `.agents/skills/verify/SKILL.md`"
Delete (left by earlier runs, each default No):
  D1 .verify/runs/: 4 run folders, 2.1M
  D2 .verify/tmp/: 12 entries, 48M
Ask: F8 "Export CSV" has no expected result in the repo. What should it produce?
Reply: approve all · approve <IDs> · change … · stop
```

An update to an existing verify skill shows the diff for each changed file instead of `(new)`.

## Step reports

After each step, print a compact block: one `√` or `×` line per check, then `Result: PASS | FAIL | PARTIAL`.

```text
◆ Detect (step 1 of steps 0–7)
··································································
  App classified:        √ web app (next in package.json:14)
  Boot command sourced:  √ npm run dev (package.json:7)
  Ready signal sourced:  √ GET /api/health (src/app/api/health/route.ts:3)
  Drivers listed:        × no browser tool; curl only
  ____________________________
  Result:        PARTIAL
```

| Step | Checks |
|---|---|
| 0 Prepare | `Git repository`, `Pre-sync list saved`, `Base recorded`, `Existing verify skill checked` |
| 1 Detect | `App classified`, `Install, build, boot sourced` (or `unknown` listed), `Ready signal sourced`, `Drivers listed` |
| 2 Map | `Boot and main path first`, `Every row has a source`, `Expected results observable`, `Rows needing input listed` |
| 3 Plan | `Plan shown`, `Approval received` (or no user, with the reason), `Installs separate and default No` |
| 4 Write | `Sync done or skipped with reason`, `Only approved files written`, `Copies identical`, `No <…> placeholder left`, `Nothing outside the repo` |
| 5 Stress test | `3 runs completed`, `Per-step comparison done`, `Flaky steps reported`, `Teardown after every run` |
| 6 Pointer | `AGENTS.md exists`, `Approved`, `At most one line added` (or skipped, with the reason) |
| 7 Report | `.verify/tmp cleaned`, `Files and statuses listed`, `Final Report printed` |

A skipped optional step reports `— skipped` with the reason and `Result: PASS`.

## Clean-up

Run it after the last teardown, before the Final Report, at every end of a run that started executing commands (Step 4, or Step 5 when only stress-testing): a full run, a failed or declined install, a port conflict, a user stop. A run that stopped earlier wrote nothing under `.verify/`: do nothing and never create it. A question waiting for the user is not an end.

1. **Empty `.verify/tmp`**, and nothing else, only when the list saved in Step 0 is empty or the user approved deleting every entry on it:

   ```bash
   V="$(git rev-parse --show-toplevel)/.verify"
   [ -d "$V/tmp" ] && [ ! -L "$V" ] && find "$V/tmp" -mindepth 1 -delete
   ```

   Otherwise skip this command: delete only the entries missing from that list (this run's) and those the user approved, each by its exact path, and report the rest under `Decision:`.
2. **Keep the rest of `.verify/`:** `cache/` and `data/`, because the verify skill reuses them on every run; `runs/` and `logs/`, because they are the evidence for the report. Installs the user approved (`node_modules/`, `.venv/`) stay too: the verify skill needs them. So does what the app's own commands wrote outside `.verify/`, such as `.next/`, `dist/` or `target/`: the next build or run reuses it. To find it, run `git status --porcelain --ignored --untracked-files=normal` again and compare it with `.verify/logs/before.txt`. A new `??` or `!!` entry was created by this run. One that was already listed was refreshed when `find <path> -newer .verify/logs/before.txt | head -n 1` prints something. Leave out `.verify/` and the files the plan wrote. If the run started the repo's compose stack, its volumes and an image it pulled stay for the next start (sizes: `docker system df -v`).
3. **Report** each thing that stays under `Evidence:` with its full path, its `du -sh` size and the reason.
4. **Earlier runs:** Step 3 lists their `.verify/runs/` folders and `.verify/tmp` entries with sizes. Delete, by exact path, only the items the user approved; the others stay.

If a deletion is denied or fails, do not try another way: report the path and size.

## Final Report

The four-line block that ends every run, stops included. It follows the Step 7 summary and never replaces it.

### Status

| Status | When |
|---|---|
| `COMPLETE` | The approved files were written and the three runs agree on every step. A step that fails in all three runs is still reported. `COMPLETE (no app)` when the repo has nothing to boot or run |
| `PARTIAL` | No user was present to approve, so nothing was written; the user approved only part; a step was flaky; or rows stayed `UNVERIFIED` |
| `BLOCKED` | Nothing was written: not a git repository, the sync stopped, or the request is out of scope |

### Fill rules

- `Result:` the status, the verify skill's path, the app type, the feature count, and the statuses across the runs.
- `Evidence:` the sourced boot and ready commands, each run's duration, the log folder, what stays in `.verify/` and outside it, with path, size and reason (*Clean-up*), and the sync line. Cite only commands that ran.
- `Uncertainty:` `UNVERIFIED` rows and why, flaky steps with their three results, stable failures, assumptions the user approved (a ready timeout, a missing lockfile), and paths outside the repo the app writes to.
- `Decision:` what waits on the user (expected results to give, variables to set, fixes to approve, installs declined), or "No approval needed". Then the remaining action, such as reviewing and committing the new files.

### PARTIAL example (no user present)

```text
Result: PARTIAL. Detected a CLI (pyproject.toml:7-8, [project.scripts]) and drafted .claude/skills/verify/ with 5 features; nothing was written or run because no user is present to approve the plan.
Evidence: commands sourced: python3 -m wordcount count tests/fixtures/sample.txt (README.md:10), python3 -m wordcount --version (wordcount/cli.py:13); install: none needed (no dependencies declared); draft and plan printed above.
Uncertainty: the stress test has not run; F5 (unknown command) expects argparse's exit 2 and "invalid choice" (wordcount/cli.py:14), framework behaviour rather than a repo test.
Decision: Approve the plan (W1-W4, R1-R2) to write the files and run the stress test.
```

### BLOCKED example

```text
Result: BLOCKED. Nothing was written: /work/site is not a git repository.
Evidence: `git rev-parse --show-toplevel` failed with "not a git repository".
Uncertainty: None beyond the checks listed.
Decision: Run verify-setup inside a git repository.
```

### Reader checks

Before printing the block, confirm:

1. **Result findable:** the first line states the status and what was written.
2. **Facts and assumptions separated:** each verified item names its command or file; each assumption is labeled.
3. **Claims traceable:** each count cites the feature map or a run log.
4. **Next decision clear:** `Decision:` names what waits on the user, or says nothing does.
