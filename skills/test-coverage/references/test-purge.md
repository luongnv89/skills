# Purge mode: remove tests that protect nothing

For a suite that is slow, flaky, breaks on every redesign, or is full of tests that cannot catch a bug. It measures first, protects every test with a record of catching mistakes, then proposes what to delete, replace and trim.

Purge mode replaces Workflow Steps 1–4. It is the only mode that may change a pre-existing test, and only the tests on the list the user approved. Repo Sync and Step 0 still apply (branch name `test/purge`). Production code is never changed.

## Rules

1. Nothing is deleted, replaced or trimmed before the user approves the list.
2. Never delete a test because it fails or is flaky. A flaky test that covers real behavior is fixed or reported.
3. Never add a skip, a retry or a rerun to make a number better, and never lower a coverage threshold.
4. A test whose value is unclear stays.

## 1. Baseline

1. Record the existing coverage outputs (`unit-test-quality.md` → *Clean-up*, item 1).
2. Run the full suite 10 times with the same command, one after the other. Save each run's per-test results and durations with the runner's own report (`--junitxml`, `go test -json`, a JSON reporter) in a run folder outside the repo: `mktemp -d "${TMPDIR:-/tmp}/test-coverage-purge.XXXXXX"`. Print its path. If one run takes more than 5 minutes, tell the user the total time and offer 3 runs.
3. Record the median total time, the slowest 20 tests, the coverage, and each test that passed in some runs and failed in others. A test that fails in all 10 runs → stop, `BLOCKED — suite is red`, as in expand mode.
4. With `gh`, record CI over the last 30 days from `gh run list --workflow <test workflow> --created ">=<date>" --json databaseId,attempt,conclusion,startedAt,updatedAt --limit 500`: the median wall time, and how many successful runs with `attempt` above 1 had a failed first attempt (`gh api 'repos/{owner}/{repo}/actions/runs/<id>/attempts/1' --jq .conclusion` prints `failure`). Their share of all listed runs is the false-failure rate. No `gh`, or no runs in that time → write `not measured` and the reason.

## 2. Find the good tests

A **good test** caught a real mistake: it failed, then passed after a change to the code, not to the test. It is protected: never deleted, and replaced or trimmed only if the user names it. Look in:

- Failed CI runs on pull requests, last 30 days: `gh run list --status failure --created ">=<date>" --json databaseId,headBranch,headSha,workflowName --limit 500`, then `gh run view <id> --log-failed`. Compare with the next green commit on the branch. A log that is gone is no evidence.
- Local agent sessions, when the user allows reading them: the test failures in this repo's transcripts and the edit that followed. Transcripts are private: use test names only, and copy nothing else.
- `git log`: a test added in a commit whose message names a bug fix is only a **candidate**. When step 3 would delete, replace or trim it, undo by hand the part of the fix the test is named after, run the test, and restore the code as in step 3. It fails, or the fix cannot be undone or is in a file on the pre-sync list → protected. It passes → it never guarded the fix, and its step 3 verdict stands.

Keep the evidence (run, commit or session date) with each good test.

## 3. Sort the rest

**Ask one question first**, unless the request already answers it: which areas need no tests, such as an internal playground or the wording of a landing page. Name up to five candidates you saw, with their test count and seconds, and say how long sorting will take (about one test run per test you check). No answer → no area: never propose a test for deletion because of where it is.

Split the remaining tests over read-only subagents, about 40 tests each, on a small, cheap model when one can be chosen. Without subagents, sort them yourself. Each test gets one verdict and one reason:

| Verdict | When |
|---|---|
| delete | it cannot fail; it repeats what the type checker already proves; it tests the framework or language; it only checks that a removed feature is still gone, and its return would harm nobody; it repeats another test's input and assertion; it only pins the look, the markup or the wording; the user named its area |
| replace | it is the only test that catches a real mistake, but it is **brittle**: it finds the element or sees the mistake through exact markup, a class name, a style, a snapshot, private state, or a mock that does not act like the real thing, unless that exact output is the product (a Markdown renderer, a class-name helper; not a page or a component) |
| trim | it has a real check next to waste: many rows that take the same branch, a large fixture or a whole page for one field, `sleep()` instead of waiting for the event, or a brittle line (a class name, an element count) beside a good assertion. A trim only removes; a new assertion is a replace |
| keep | anything else |

`unit-test-quality.md` → *Useless-test patterns* describes the shapes. A test that was edited again and again in commits that changed only the look or the wording is a likely brittle one: `git log --oneline -- <test file>`.

### Check with a planted mistake

Check every `delete` and `replace`, every part a `trim` would cut, and every `keep` that is brittle. Other keeps need no check. Skip only a test in an area the user named.

**Plant a mistake, not a redesign.** A mistake is a change that a user or a calling program would report: a button that does nothing, a wrong amount, a missing error, output that is gone, a control without a name for screen readers, unreadable text, a tap target that is too small. A new class name, spacing, wording or element that works as well as before is a redesign, and a test that fails on it proves nothing. So is a slogan that is gone. Text that a user must act on, or that a law or contract requires, is behavior; so is markup or CSS that the code exists to produce (a Markdown renderer, a class-name helper). Not sure which it is → treat it as a mistake.

Plant the mistake that the test's name describes, then one for each other thing it asserts, one at a time, in the code it covers. For a test without assertions, the mistake is an error thrown; for a removed feature, its return, unless that would harm nobody (a redesign). Run the whole suite if that takes under a minute; otherwise run this test, the tests that import the file, and those that read it as text. Read the failure message: a missing `await` can put the blame on the next test. Restore the file with `git checkout -- <file>` each time. Never plant a mistake in a file on the pre-sync list; a test you cannot check (skipped here, or reading a build you did not redo) stays.

For a trim, judge only the part: the test's other lines and rows count as others, "delete" means cut the part, and "replace" applies to the whole test.

| Over all its planted mistakes, this test | Verdict |
|---|---|
| fails, but others (or the type checker) always fail with it | delete |
| never fails at all | plant one more, in the exact value it asserts. Still nothing → it cannot fail: delete |
| fails alone at least once, and is not brittle | keep |
| fails alone at least once, and is brittle | replace. When the project's test tools cannot see the behavior (jsdom has no layout, so no tap size; the build output), keep it and list it under `Uncertainty:` as needing a browser or build check |
| has no mistake you can name, only redesigns | delete, with the redesign you tried as the reason |

A mistake that no test notices is a gap: name it under `Uncertainty:` and offer expand mode for it.

**Then check the deletes and cuts together.** Two copies can each go because the other one fails. For every planted mistake that a test failed on, at least one check that failed must remain after the deletes and cuts, or be replaced; if none does, keep the clearest one, or replace it when it is brittle.

## 4. Ask

Save the full list in the run folder: test, verdict, reason, planted mistake, failing tests. Show the baseline, then: how many tests stay, are replaced, are trimmed and are deleted; the seconds each group takes; the coverage of the suite with the deletes deselected (ignore a test file when all its tests go), over the same source files; 20 examples with the least certain first; every delete whose reason is look, markup, wording or area, grouped by file; each replace with the behavior its new test will check; the protected tests, the brittle ones first, since only the user can release them; the flaky tests with their visible cause. Give the path of the full list.

Ask for one yes. Accept names to leave out and protected tests to release, check the released ones as in step 3, and show the changed list again. Nobody can answer → end `PARTIAL — list not approved` with no test changed: keep the run folder for the user and give its path and size, and remove the empty branch as Step 0 does for `BLOCKED`.

## 5. Apply and measure

1. **Replace, one at a time.** Write the new test first, by the rules of `unit-test-quality.md` for new tests, with the libraries the project has. It asserts what the user or caller gets (find an element by role, label or text). It must pass on the real code, twice on its own; fail on every planted mistake the old test failed on (write more than one test if needed); and still pass after a redesign that broke the old test (rename the class, change the element around it, never the role, label or text the new test checks). Restore the code after each. Only then delete the old test, in the same commit. If the new test misses one of these after one fix, remove it, keep the old test and report it.
2. Delete and trim in small commits, one group each. Delete a fixture or helper only when nothing else uses it.
3. After each commit, run the full suite. A test that passed before and fails now depended on a deleted one: restore the group and report it.
4. Run the suite 10 times again (3 if the baseline had 3) and measure the coverage over the same source files as before: a file that no test imports any more can drop out of the total. For every branch that is no longer covered, either restore the test or name it in the report as an accepted loss.
5. Ask before pushing the branch and opening **one** pull request with the before and after table. Then read the CI wall time from its run.
6. If the CI wall time did not drop, find what holds it up (a slower parallel job, dependency install, a build) and name it. `devops-pipeline` fixes it: offer that as the next step.

## 6. Report

```
Result:       COMPLETE — 1,240 → 702 tests, suite 184 s → 71 s, coverage 81.2% → 81.0%
Evidence:     10 runs before and after; 538 deletes, 520 checked with planted mistakes, 18 in areas you named
              10 brittle tests replaced; each new test failed on the same planted mistakes
              CI wall time 9m40s → 5m12s on PR #88; false failures 6% before, not yet known after
              23 good tests protected (caught a regression in the last 30 days)
Uncertainty:  2 branches in src/export.py are no longer covered; 3 flaky tests kept, cause named below
              4 brittle tests kept: tap size needs a browser check
Decision:     review and merge PR #88
```

`COMPLETE` when the approved list was applied, the suite is green and both measurements ran. `PARTIAL` when part of it was declined, restored or not measured. `BLOCKED` when the suite was red or the sync failed. A tool version other than the one the repo asks for goes under `Uncertainty:`.

Then do the *Clean-up* of `unit-test-quality.md`, and, unless the list still waits for an answer, delete this run's folder:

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
