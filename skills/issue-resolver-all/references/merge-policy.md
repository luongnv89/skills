# Merge policy — what a SESSION does with a pull request auto-pilot left open

You are a SESSION worker. Read this file after your auto-pilot run printed its final summary. It is the only statement of the POLICY MERGE rule. Apply it as written. When a case is not covered, or a value this file asks for is missing or unreadable, leave the pull request open.

Your prompt gives the values this file uses: the switches `ci` and `sensitive`, the base branch `{base}`, your worker name `{name}`, and the lock path `{merge_lock}`.

| Switch | Values | Meaning |
|---|---|---|
| `ci` | `ignore` / `require` | `ignore`: CI status never blocks a POLICY MERGE. `require`: every check must be green on the commit that merges |
| `sensitive` | `accept` / `hold` | `accept`: a merge floor unmet only for a sensitive change is overridden. `hold`: it is not |

If your prompt says `strict`, make no POLICY MERGE: write the result file and stop.

## What this policy never changes

- auto-pilot ran with its own gates, its own config and an untouched `.idd.yml`. This policy starts only after its final summary.
- A pull request that auto-pilot merged needs nothing more.
- An issue with no pull request stays as auto-pilot left it. That includes a resolve the sensitive-change gate stopped: no pull request exists, so nothing can be merged. Report it; the user re-runs that issue interactively.
- A pull request outside your issue list is never yours to merge.

## Step 1 — Pick the candidates

A candidate is a pull request of your issue list whose iteration auto-pilot ended `left_open`, and whose review ran in this run and returned its values to you: `result`, `remaining_issues`, `followup`, `merge_floor`, `tests_passed` and `reviewed_head`. A pull request with no review return in this run is not a candidate.

A candidate is **eligible** only when every check below passes. A check passes on a value you read, never on the absence of a complaint: auto-pilot stops at the first gate that fails, so a gate it never reached is not a gate that passed.

| # | Check | Passes when |
|---|---|---|
| 1 | Review clean | `result` is `PASS`, `remaining_issues` is empty, and `followup` is null |
| 2 | Review tests | `tests_passed` is `true` |
| 3 | Merge floor | `merge_floor` starts with `met@`; or it is `unmet: sensitive change (…)` and `sensitive=accept` |
| 4 | Dependencies | every issue named in a `Depends on #N` or `Blocked by #N` line of the originating issue's body is `CLOSED` (`gh issue view N --json state`) |
| 5 | No ask, not critical | auto-pilot wrote no ask on the issue in this run, and the issue carries no label listed in `autopilot.critical_labels` |
| 6 | GitHub state | `gh pr view P --json state,mergeable,reviewDecision,headRefOid,baseRefName` shows `OPEN`, `MERGEABLE`, a `reviewDecision` other than `CHANGES_REQUESTED`, and `baseRefName` equal to `{base}`. When `mergeable` reads `UNKNOWN`, read again after 10 seconds, three times at most |
| 7 | Reviewed head | `headRefOid` equals `reviewed_head` |
| 8 | Named reason | you can quote the line auto-pilot printed when it left this pull request open, and every reason in it is in the overridable table |

Overridable reasons:

| Reason auto-pilot gave | Overridable when |
|---|---|
| The review ended clean, and auto-pilot's merge step then found CI not green: a failing check, a pending check, no check, or a check set not yet confirmed | `ci=ignore` |
| Merge floor unmet, and its only reason is `sensitive change (…)` | `sensitive=accept` |
| Stale merge authorization because the base branch advanced while the head did not move | always |

A CI failure that the review itself reported as a finding is not the first row: it leaves `remaining_issues` non-empty, so check 1 fails.

Reasons that are never overridable:

| Reason | Why it stays open |
|---|---|
| Unresolved review findings, a partial result, or exhausted review cycles | The change is not known to be correct |
| Local tests failed, or no test ran | Local tests are the only check this policy has left |
| Merge floor unmet for any other reason: acceptance criteria unverified or `(needs review)`, bug proof missing, `risk tier unknown` | The issue is not shown to be solved |
| Merge conflict, or `mergeable` is not `MERGEABLE` | GitHub cannot merge it |
| A human requested changes | A person said no |
| An unmerged dependency (`blocked_by_dependency`) | Merging would break the order |
| An ask written on the issue, or a critical label on it | The decision belongs to a maintainer |
| A head that moved after the review | It holds commits no review saw |
| A secret-scan stop, or any stop auto-pilot calls a safety stop | Those stops are not merge gates |

## Step 2 — Integrate and test under the merge lock

Local tests replace CI here, so they must pass on the exact commit that will merge, and that commit must contain the live tip of `{base}`. Other SESSIONS run this policy at the same time, so only one SESSION at a time runs Steps 2 and 3. Handle one eligible candidate at a time.

**The lock.** You hold it only while `cat "{merge_lock}/owner"` prints your name.

- Take it with this call, under a tool timeout of at least 600 seconds:
  ```bash
  [ -d "$(dirname "{merge_lock}")" ] || { echo "merge lock directory missing"; exit 2; }
  tries=0
  until mkdir "{merge_lock}" 2>/dev/null; do
    tries=$((tries + 1)); [ "$tries" -ge 27 ] && { echo "merge lock busy"; exit 1; }; sleep 20
  done
  echo "{name}" > "{merge_lock}/owner"
  ```
- Exit 1: run the call again, six calls at most. After the sixth, leave the pull request open with the reason `merge lock busy`. Exit 2: leave it open with the reason `merge lock unavailable`. In both cases you do not hold the lock: release nothing.
- Release it whenever Step 2 or Step 3 ends after you took it, for every outcome, with a command that only removes your own lock:
  `[ "$(cat "{merge_lock}/owner" 2>/dev/null)" = "{name}" ] && rm -f "{merge_lock}/owner" && rmdir "{merge_lock}"`
- After the release, return the checkout to the base branch: `git checkout "{base}" && git pull --rebase origin "{base}"`.

With the lock held:

1. Repeat checks 6 and 7 of Step 1. If either fails now, release the lock and leave the pull request open with that check as the reason.
2. Set `verified_head` to `reviewed_head`.
3. Read how far `verified_head` is behind the base:
   `gh api "repos/{owner}/{repo}/compare/{base}...<verified_head>" --jq .behind_by`
   (`{owner}` and `{repo}` are `gh`'s own placeholders: type them as written.)
4. If `behind_by` is above 0, bring the base in and prove the update added nothing else:
   1. Run `gh pr update-branch P`. If it fails, leave the pull request open with the reason `conflict with base`.
   2. Read the new head: `gh pr view P --json headRefOid --jq .headRefOid`. Call it `new_head`.
   3. Run `git fetch origin "{base}" && git fetch origin "pull/P/head"`.
   4. `git rev-list --parents -n 1 "<new_head>"` must print exactly three ids: `new_head`, then `verified_head`, then one more. Call the third `base_parent`.
   5. `git merge-base --is-ancestor "<base_parent>" "origin/{base}"` must exit 0.
   6. `git merge-tree --write-tree "<verified_head>" "<base_parent>"` must print the same id as `git rev-parse "<new_head>^{tree}"`.
   7. If any of 4 to 6 does not hold, leave the pull request open with the reason `unreviewed commits on the head`.
   8. Set `verified_head` to `new_head`.
5. Call `verified_head` the `tested_head`. Check it out: `git fetch origin "pull/P/head" && git checkout --detach "<tested_head>"`. Confirm `git rev-parse HEAD` prints `tested_head`.
6. Run the repository's documented full test command, the one its agent instructions, contributing guide or README names. If you find none, leave the pull request open with the reason `local tests not run`.
7. If the command exits non-zero, leave the pull request open with the reason `local tests failed`. Do not fix the code in this step.
8. With `ci=require` only: run `gh pr checks P --watch --fail-fast` under a tool timeout of 600 seconds. It must exit 0, and `gh pr view P --json headRefOid --jq .headRefOid` must still print `tested_head`. Anything else, a timeout or "no checks" included: leave the pull request open with the reason `CI not green`.

## Step 3 — Merge (still under the lock)

1. Read the merge method from `review.merge_method` in `.idd.yml`; without it, use `squash`.
2. Check once more and merge, in one shell call so that as little time as possible passes between the two:
   ```bash
   head="$(gh pr view P --json headRefOid --jq .headRefOid)"
   behind="$(gh api "repos/{owner}/{repo}/compare/{base}...<tested_head>" --jq .behind_by)"
   echo "head=$head behind=$behind"
   [ "$head" = "<tested_head>" ] && [ "$behind" = "0" ] \
     && gh pr merge P --<method> --match-head-commit "<tested_head>" --delete-branch
   ```
3. If the head differs from `tested_head`, leave the pull request open with the reason `head moved`.
4. If `behind` is not `0`, the base advanced during the tests. Go back to Step 2 item 3 once. If the second round ends here again, leave the pull request open with the reason `base kept moving`.
5. Confirm `gh pr view P --json state --jq .state` prints `MERGED`. If it does not, run `gh pr merge P --disable-auto` so no merge stays armed, and record `left_open` with the merge command's error text as the reason.
6. Confirm the issue closed: `gh issue view N --json state --jq .state`. If it is still `OPEN` and the pull-request body's first line is `Closes #N`, close it with `gh issue close N --comment "Resolved by #P"`.
7. Release the lock and return to the base branch, as Step 2 says.

One gap remains, and the root agent reports it: a sibling SESSION's own auto-pilot merge does not take this lock, so the base can still advance in the moment between the check and the merge in item 2. `--match-head-commit` pins the head, not the base.

Never force-push, never merge without `--match-head-commit`, and never remove a lock whose `owner` is not your name.

## Step 4 — Record

For each POLICY MERGE, add to that issue's entry in the result file:

- `"merged_by": "policy"`
- `"overrides"`: what you overrode, from `"ci"`, `"sensitive"` and `"base"`
- `"tested_head"`: the 40-character commit the tests passed on
- `"test_command"`: the command you ran

For each candidate you left open, set `"outcome": "left_open"` and a `"reason"` in this file's wording. The root agent checks every entry against GitHub, so record what happened, not what was intended.
