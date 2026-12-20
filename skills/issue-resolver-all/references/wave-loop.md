# The WAVE loop

Read this at Step 4 and follow it for WAVE `k` = 1, 2, … until the plan's last WAVE or `--waves K`. It uses values recorded earlier: `skill_dir`, `here`, `rex_md`, `run_dir`, `sessions_dir`, `base`, `max_sessions`, `ira_session`, `rex_session`. Apply the *Prerequisites* export in every Rex shell call, including those in `rex_md`. The dependency lease `ira_session` is not the Rex session.

Two definitions hold through the loop:

- A SESSION is **finished** when its result file exists and is valid (`references/worker-prompt.md` → *Result file*). A worker's status never finishes a SESSION: a worker can end a turn early and resume by itself.
- A SESSION is **open** when it is not finished: still working, `blocked`, `lost` or `timed_out`.

## 4.1 Gate the WAVE on live state

1. Apply rex-agent's context gate now, before any spawn. On a HANDOFF, name `run_dir` in the brief: `plan.json`, `state.json` and `ledger.json` there let the successor resume.
2. Read WAVE `k`'s issues and its `blockers` list from `$run_dir/plan.json`.
3. For each of those numbers, run `gh issue view N --json number,state`.
4. Run the gate and save it: `python3 "$skill_dir/scripts/waves.py" "$run_dir/plan.json" --wave "$k" --closed "$closed" > "$run_dir/wave-$k.json"`, where `closed` lists the numbers whose state is `CLOSED` (`''` for none). Print the same call with `--text`. The gate reads the saved plan, never the triage file again.
5. Record every `held` and `dropped` issue in the LEDGER with its reason.
6. If the WAVE has no SESSION, print its report and go to the next WAVE.

## 4.2 Prepare one SLOT per SESSION

1. Count the worker blocks of this run that are still open from earlier WAVES. The window holds the root block and `max_sessions` workers; the free columns are `max_sessions` minus that count.
2. Follow `references/session-slots.md` to find usable SLOTS.
3. If the WAVE has more SESSIONS than free columns or usable SLOTS, re-run 4.1 step 4 with `--max-sessions N` added, where N is the smaller of the two.
4. If that number is 0, stop the WAVE loop and report `BLOCKED`.

## 4.3 Start the workers

Follow rex-agent's spawn phase in `rex_md`:

1. Resolve and relay the inherited launch profile once per WAVE.
2. Mark each SLOT before its worker starts: `printf '%s %s\n' "$ira_session" "<session>" > "$slot/.git/ira-in-use"`.
3. Start one worker per SESSION, named `ira-<session>` (for example `ira-w1-s2`), with `--cwd` set to its SLOT.
4. Record the `name` and `block_id` each start printed.
5. If a start exits 3, the worker booted into a dialog (a new SLOT asks for folder trust once). Focus the block, tell the user, and wait for them. Never answer the dialog.
6. If a start fails for another reason, stop the WAVE before any dispatch. Remove the marker of each SLOT whose worker never started.

## 4.4 Dispatch

1. Build one prompt per SESSION from `references/worker-prompt.md`.
2. Write the `{worker name: prompt}` object to `$run_dir/wave-$k.prompts.json` with a JSON serializer.
3. Write `$run_dir/state.json`: `ira_session`, the WAVE number, the merge-policy switches, `max_sessions`, and for each SESSION its worker name, block ID, SLOT, issue list, result path, and `dispatched_at` (`date +%s`).
4. Send the prompts: `python3 "$here/agent.py" dispatch "$run_dir/wave-$k.prompts.json" --timeout 60 --json`.
5. Read each target's outcome. The command exits non-zero when a target did not settle within 60 seconds, which is the expected case: `timeout` means the prompt was delivered and the worker is working. For `blocked`, `stalled` or any other outcome, follow rex-agent's exit-code table and never resend blindly.

## 4.5 Wait

Repeat one wait cycle until every SESSION of the WAVE is finished, lost or timed out; a blocked worker keeps the loop going. Run the cycle as one shell call with a timeout of at least 600 seconds, with one `wait` line per SESSION that is not finished, lost or timed out:

```bash
export REX_SESSION="$rex_session"
t0=$(date +%s)
python3 "$here/agent.py" wait "$block_1" --timeout 540 >"$run_dir/wait-1.json" 2>&1 &
python3 "$here/agent.py" wait "$block_2" --timeout 540 >"$run_dir/wait-2.json" 2>&1 &
wait
[ $(( $(date +%s) - t0 )) -ge 60 ] || sleep 300
python3 "$here/agent.py" fleet
find "$run_dir" -name '*.result.json'
```

The `sleep` keeps a cycle from spinning when every `wait` returns at once, as it does for a blocked or idle worker. One SESSION turn can run for hours, so this loop re-waits until the budget; for SESSION turns it replaces rex-agent's limit of two or three re-waits. Do not apply the context gate inside this loop.

After each cycle, for each SESSION that is not finished:

| Observation | Action |
|---|---|
| Its result file exists and is valid | The SESSION is finished |
| The worker is `blocked` | Focus its block and tell the user, once per dialog. Never type into it |
| The fleet listing shows the worker `exited`, `no-agent` or `unverified` | Capture its screen as rex-agent directs, then mark the SESSION `lost` |
| The worker is `idle`, `done` or `error` with no result file, in two cycles in a row | Send one prompt with `agent.py prompt "$block" - --timeout 60`: `Continue your task. If you have finished, write your result file now: <result path>`. A `timeout` outcome is expected. One such prompt per SESSION |
| More than `--session-minutes` passed since `dispatched_at` | Mark the SESSION `timed_out`. Leave the worker running |

## 4.6 Collect and verify

For each issue the WAVE started:

1. Run `gh issue view N --json state,closedByPullRequestsReferences`.
2. Take the pull-request number from the result file, or from `closedByPullRequestsReferences` when the SESSION has no valid result. With a number, run `gh pr view P --json state,mergedAt,url,baseRefName`.
3. Write the LEDGER outcome from GitHub's answer, never from the worker's claim:

| LEDGER outcome | Condition |
|---|---|
| `merged` | pull request `MERGED` into `base` and issue `CLOSED` |
| `merged_by_policy` | the same, and the result records a POLICY MERGE; keep its `overrides` and `tested_head` |
| `left_open` | pull request `OPEN` and the SESSION finished; keep the worker's reason |
| `no_pr` | no pull request and the SESSION finished; keep the worker's `failed` or `skipped` reason |
| `unknown` | the SESSION is open and GitHub does not show a merge, or GitHub contradicts the result; record both facts |

## 4.7 Close the WAVE

1. List the fleet with `python3 "$here/agent.py" fleet`.
2. Close only blocks that this run started, whose role is `worker`, and whose SESSION is finished: `rex block close -s "$rex_session" <block_ids...>`. Leave the block of an open SESSION for the user.
3. Remove a SLOT's marker (`rm -f "$slot/.git/ira-in-use"`) when its SESSION is finished, or is `lost` with a block that shows `exited` or `no-agent`. Keep every other marker: that worker may still use the SLOT.
4. If `$run_dir/merge.lock` exists, read `$run_dir/merge.lock/owner`. The lock serves the whole run, so the owner can be a worker of an earlier WAVE. Remove the lock (`rm -f "$run_dir/merge.lock/owner"; rmdir "$run_dir/merge.lock"`) only when the owner's SESSION is finished, or is `lost` with a block that shows `exited` or `no-agent`, and name the owner in the WAVE report. Remove it too when no SESSION of this run is open. In every other case leave it: that worker may be merging.
5. Run the repo sync of *Repo Sync Before Edits* in SKILL.md. It pulls only when `git rev-parse --abbrev-ref HEAD` prints `base`. On any other branch it skips the sync: name that branch under `Uncertainty:` in the WAVE report.
6. Save the LEDGER to `$run_dir/ledger.json` and print the WAVE report.
