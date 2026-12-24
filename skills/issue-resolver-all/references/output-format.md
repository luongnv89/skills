# Output format

Symbols: `√` pass, `×` fail, `—` context. Two-space indent. Print each block once, at the step that owns it.

## Launch banner (Step 3)

```text
◆ Issue Resolver All — launch
  Repository:    {owner_repo} ({base})
  Plan:          {W} waves · {S} sessions · {P} issues · {E} excluded
  Scope:         {all open issues | --issues {list} · {U} other open issues
                 left out · {K} listed issues run ahead of an unlisted one}
  Parallel:      up to {max_sessions} sessions per wave
  Merge mode:    balanced — a clean pull request merges, a partial one stays open
  Merge policy:  CI status {overridden | required} · sensitive-change merge
                 hold {overridden | kept}
                 A policy merge still needs a clean review and local tests
                 passing on the pull-request head, updated to the latest
                 {base}. A resolve the sensitive gate stops opens no pull
                 request, so nothing merges there.
  Slots:         {sessions_dir}/slot-N — reused, never deleted by this skill
  Teardown:      finished worker blocks close after each wave; blocked,
                 lost or timed-out blocks stay open for you
  Run files:     {run_dir}

Launch? [y/N]
```

With `--strict` the *Merge policy* line reads `strict — no merge beyond auto-pilot's own gates` and the lines under it are dropped. With `--yes` the `Launch? [y/N]` line is dropped.

**CI is reviewed** (`references/edge-cases.md` → *Launch-gate config checks*). When `review.check_ci` is `true` and CI status is overridden, add this under the *Merge policy* lines:

```text
  ⚠ CI:          review.check_ci is true on {base}. auto-pilot's review will
                 treat a red or pending check as a finding: it spends fix
                 cycles on it and leaves the pull request open, and no
                 policy merge follows. To have CI ignored, set
                 review.check_ci: false on {base} first.
```

## Step Completion Reports

Use this frame for every step. Each check row names something a command, a file or a count showed. `Criteria` counts the check rows: rows that passed over rows printed.

```text
◆ {Step name} ({context})
··································································
  {Check}:          √ pass ({observed value})
  {Check}:          × fail — {reason}
  Criteria:         √ {n}/{total} met
  ____________________________
  Result:           PASS | PARTIAL | FAIL
```

| Step | Checks |
|---|---|
| Preflight | `Git / gh / python3`, `Rex terminal` (RUN only), `Skills acquired` (names and `ira_session`), `Repo synced` |
| Plan | `Triage fresh` (its `updated` value), `Plan built` (waves · sessions · issues), `Scope` (all open issues, or the `--issues` list and the count left out), `Excluded listed` (count); in PLAN mode also `Lease released` |
| Launch Gate | `Merge mode balanced`, `Rex check`, `Banner printed`, `Approved` (yes, `--yes`, or declined) |
| WAVE k of W | `Live gate` (held and dropped), `Slots ready` (usable/needed, skipped classes), `Sessions finished` (finished/started, blocked, lost, timed out), `GitHub verified` (issues read), `Merged` (count, by policy), `Left open` (count with reasons), `Repo synced` (`×` when skipped: the checkout was not on `base`) |
| Close | `Open sessions re-read` (count), `Fleet polled` (time, blocks left open), `Lease released`, `Ledger saved` (path) |

A WAVE is `PASS` when every issue it started is `merged` or `merged_by_policy`, `PARTIAL` when at least one is, and `FAIL` when none is.

When the repo sync was skipped, the WAVE report ends with an `Uncertainty:` line naming the branch the checkout was on: `Uncertainty: repo sync skipped, the checkout is on {branch}, not {base}`.

## Final report (Step 5, and every earlier stop)

The first line is the result. Order: `Result`, `Evidence`, `Issues`, `Uncertainty`, `Decision`.

| `Result:` | When |
|---|---|
| `COMPLETE` | every planned issue is `merged`, `merged_by_policy` or `dropped` (already closed), or the plan had no runnable issue. With `--issues`, every **listed** issue must be one of those three, or a `not-found` number that reads `CLOSED`. Read each `not-found` number once with `gh issue view N --json state` before you write `Result:` |
| `PARTIAL — {n} of {m} planned issues closed` | some planned issue has another outcome. With `--issues`, write `of {m} listed issues`, and an excluded listed issue counts as not closed |
| `BLOCKED — {reason}` | a prerequisite, a dependency, the merge mode, or the SLOTS stopped the run, or a plan for `--issues` has no WAVE and a listed number does not read `CLOSED` (`no listed issue is runnable`) |
| `PLAN ONLY` | `--dry-run` |
| `CANCELLED` | the user declined the launch gate |

Illustrative example:

```text
Result: PARTIAL — 9 of 11 planned issues closed
Evidence:
  Triage: .idd/triage.json updated 2026-12-17T20:00:00Z, 13 open issues
  Plan (waves.py): 3 waves, 6 sessions, 11 planned, 2 excluded
  GitHub, read after each wave: 9 issues CLOSED, 9 pull requests MERGED, 1 OPEN
  Policy merges: 3 — #21 (ci), #22 (ci, base), #40 (sensitive)
  Fleet polled 16:42: 0 worker blocks open; lease ira-1797543023 released
  Disk: /home/me/app-sessions, 3.1G, kept: 2 slots for later runs, run files
Issues:
  #12  merged            PR #345
  #21  merged_by_policy  PR #346 · overrides ci, base · tests passed on 9f2c1ab
  #30  left_open         PR #350 · unresolved review findings
  #31  no_pr             failed: sensitive-change gate stopped the resolve
  #24  held              blocker #99 still open
  #3   excluded          needs clarification before an unattended resolve
Uncertainty:
  3 policy merges did not wait for CI. No test ran on main after the last merge.
  Worker test runs were read from result files, not repeated by the root agent.
Decision: review PR #350; run /issue-resolver 31 interactively; then re-run
  /issue-resolver-all for #24 once #99 closes.
```

Rules:

- `Evidence:` lists only checks that ran in this run, each with its source. With `--issues`, its `Plan` line names the SCOPE list and the count of open issues left out.
- `Issues:` has one row per issue in SCOPE (every open issue of the triage payload, or the `--issues` list and nothing else): its LEDGER outcome (`merged`, `merged_by_policy`, `left_open`, `no_pr`, `unknown`), or `held`, `dropped` or `excluded` with the reason, or `not_started (wave k)` for a planned issue whose WAVE never ran (`--waves K`, a stop, an interrupt). No issue is left out. In PLAN ONLY the rows are `planned (wave k)` or `excluded`.
- `Uncertainty:` always names each POLICY MERGE that overrode CI, and says whether any test ran on `base` after the last merge. Add each listed issue the plan ran ahead of an unlisted open issue (the plan's *Not waited for* lines), every `unknown` outcome, every open SESSION with its block and SLOT (its worker may still merge after this report), each skipped repo sync with the branch the checkout was on, and a failed lease release.
- `Decision:` names each action left to the user (an open pull request to review, an issue to re-run, a blocked block to answer). With none, print `Decision: No approval needed.`
- `Disk:` (under `Evidence:`, whenever `sessions_dir` exists) gives its full path, its `du -sh` size and why it stays: later runs reuse the SLOTS, a SLOT can hold work that was never pushed, and `run_dir` holds the LEDGER and the worker results. This skill never deletes it. Say that the user can, once no worker is open.
- `Decision:` also lists the *Older leftovers* below, each with its size. Never ask about them in a separate question.
- **PLAN ONLY** prints the Preflight and Plan reports, then this report. `Evidence:` covers the preflight, the triage and the plan. `Uncertainty:` says that the merge mode and the Rex terminal were not checked, and that a run triages again, so its WAVES can differ. `Decision:` names `/issue-resolver-all` as the way to act on the plan, with the same `--issues` list when the run had one, and what unblocks each excluded group.

## Older leftovers

Run this before the final report. It lists, and never deletes, the run folders and lease folders of earlier runs that have been idle for a day. A run folder that a SLOT marker names is left out: its worker may still be running.

```bash
if [ -d "$sessions_dir/runs" ]; then
  markers="$(find "$sessions_dir" -mindepth 3 -maxdepth 3 -path '*/slot-*/.git/ira-in-use' -exec cat {} +)"
  find "$sessions_dir/runs" -mindepth 1 -maxdepth 1 -type d -name 'ira-*' ! -name "$ira_session" | while IFS= read -r old; do
    printf '%s\n' "$markers" | grep -q "^$(basename "$old") " && continue
    [ -n "$(find "$old" -mmin -1440 | head -n 1)" ] || du -sh "$old"
  done
fi
find "${TMPDIR:-/tmp}/" -mindepth 1 -maxdepth 1 -type d -name 'issue-resolver-all.*' -user "$(id -un)" -mmin +1440 -exec du -sh {} +
```

Say that a run folder holds that run's LEDGER and worker results. Delete only the exact paths the user says yes to: a lease folder with the delete command of *Release in `finally`* in SKILL.md and that path as `lease_dir`, a run folder with this block. A SLOT is never on the list and never passes the check. If a deletion fails, do not try another way: report the path and size.

```bash
old="<run folder from the list>"
root="$(cd -- "$sessions_dir/runs" && pwd -P)"; real="$(cd -- "$old" && pwd -P)"; name="$(basename -- "$old")"
if [ -n "$root" ] && [ "$real" = "$root/$name" ] && [ "${name#ira-}" != "$name" ]; then
  rm -rf -- "$real"
else echo "not deleted, check failed: $old"; fi
```
