# Purge mode: remove tests that protect nothing

For a suite that is slow, flaky or full of tests that cannot catch a bug. It measures first, protects every test with a record of catching mistakes, then proposes what to trim and delete.

Purge mode replaces Workflow Steps 1–4. It is the only mode that may change a pre-existing test, and only the tests on the list the user approved. Repo Sync and Step 0 still apply (branch name `test/purge`). Production code is never changed.

## Rules

1. Nothing is trimmed or deleted before the user approves the list.
2. Never delete a test because it fails or is flaky. A flaky test that covers real behavior is fixed or reported.
3. Never add a skip, a retry or a rerun to make a number better, and never lower a coverage threshold.
4. A test whose value is unclear stays.

## 1. Baseline

1. Run the full suite 10 times with the same command, one after the other. Save each run's per-test results and durations with the runner's own report (`--junitxml`, `go test -json`, a JSON reporter) in a run folder outside the repo: `mktemp -d "${TMPDIR:-/tmp}/test-coverage-purge.XXXXXX"`. Print its path. If one run takes more than 5 minutes, tell the user the total time and offer 3 runs.
2. Record the median total time, the slowest 20 tests, the coverage, and each test that passed in some runs and failed in others. A test that fails in all 10 runs → stop, `BLOCKED — suite is red`, as in expand mode.
3. With `gh`, record CI over the last 30 days: the median wall time of the test workflow, and how many failed runs passed again on the same commit. That share is the false-failure rate. Without `gh`, write `not measured`.

## 2. Find the good tests

A **good test** caught a real mistake. It is protected: never deleted, and trimmed only if the user names it. Look for a test that failed and then passed after a change to the code, not to the test:

- Failed CI runs on pull requests, last 30 days: `gh run list --status failure --created ">=<date>" --json databaseId,headBranch,headSha,workflowName --limit 500`, then `gh run view <id> --log-failed`. Compare with the next green commit on the branch.
- Local agent sessions, when the user allows reading them: the test failures in this repo's transcripts and the edit that followed. Transcripts are private: use test names only, and copy nothing else.
- `git log`: a test added in the same commit as a bug fix.

Keep the evidence (run, commit or session date) with each good test.

## 3. Sort the rest

Split the remaining tests over read-only subagents, about 40 tests each, on a small, cheap model when one can be chosen. Each test gets one verdict and one reason:

| Verdict | When |
|---|---|
| delete | it cannot fail; it repeats what the type checker already proves; it tests the framework or language; it only checks that a removed feature is still gone; it repeats another test's input and assertion |
| trim | it has a real check inside a slow or repeated body: many rows that take the same branch, a large fixture for one field, `sleep()` instead of waiting for the event |
| keep | anything else |

`unit-test-quality.md` → *Useless-test patterns* describes the shapes.

**Check every `delete` before proposing it.** Plant one realistic bug in the code the test covers and run the tests of that area. If only this test fails, it is the only protection: change the verdict to keep. Restore the file with `git checkout -- <file>` each time. Skip this only for a test with no assertion at all, or one whose subject no longer exists. Never plant a bug in a file on the pre-sync list.

## 4. Ask

Show the baseline, then: how many tests stay, are trimmed and are deleted; the seconds and coverage each group accounts for; 20 examples with the least certain first; the protected tests; the flaky tests with their visible cause. Give the path of the full list.

Ask for one yes. Accept names to leave out, and show a changed list again. Nobody can answer → end `PARTIAL — list not approved` with nothing changed.

## 5. Apply and measure

1. Delete and trim in small commits, one group each. Delete a fixture or helper only when nothing else uses it.
2. After each commit, run the full suite. A test that passed before and fails now depended on a deleted one: restore the group and report it.
3. Run the suite 10 times again (3 if the baseline had 3) and measure the coverage. For every branch that is no longer covered, either restore the test or name it in the report as an accepted loss.
4. Ask before pushing the branch and opening **one** pull request with the before and after table. Then read the CI wall time from its run.
5. If the CI wall time did not drop, find what holds it up (a slower parallel job, dependency install, a build) and name it. `devops-pipeline` fixes it: offer that as the next step.

## 6. Report

```
Result:       COMPLETE — 1,240 → 702 tests, suite 184 s → 71 s, coverage 81.2% → 81.0%
Evidence:     10 runs before and after; 538 deletes, each checked with a planted bug or without assertions
              CI wall time 9m40s → 5m12s on PR #88; false failures 6% before, not yet known after
              23 good tests protected (caught a regression in the last 30 days)
Uncertainty:  2 branches in src/export.py are no longer covered; 3 flaky tests kept, cause named below
Decision:     review and merge PR #88
```

`COMPLETE` when the approved list was applied, the suite is green and both measurements ran. `PARTIAL` when part of it was declined, restored or not measured. `BLOCKED` when the suite was red or the sync failed.

Then do the *Clean-up* of `unit-test-quality.md`, and delete this run's folder:

```bash
# clean-up: test-coverage-purge.*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/test-coverage-purge.*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'test-coverage-purge.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```
