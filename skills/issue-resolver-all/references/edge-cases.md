# Edge cases

Read the row for the situation you are in. A stop always releases the lease and prints the final report first.

| Situation | Response |
|---|---|
| Merge mode is not `balanced`, or only the legacy `autopilot.auto_merge` key is set | Stop with the *Merge mode* block below. Never edit `.idd.yml` |
| `review.check_ci` is `true` and CI is red or never finishes | auto-pilot's review reports CI as a finding, so those pull requests stay `left_open` and no POLICY MERGE applies. Print the banner warning; the user sets `review.check_ci: false` on `base` to have CI ignored. Never change the config yourself |
| The checkout is not on `base` (another branch, or a detached HEAD) | No fetch, pull, rebase or stash runs on that branch. Before Step 1, stop with `Result: BLOCKED` and ask the user to switch to `base`: triage would sync that branch by its own rules. After a WAVE, skip the sync, name the branch under `Uncertainty:`, and tell the user that the checkout must be on `base` for the next sync |
| RUN cannot verify the Rex pane | Stop with the *Rex terminal* block below. Offer `--dry-run`, which needs no Rex |
| Triage finds no open issue, or the plan has no WAVE | `Result: COMPLETE — no runnable issue`; list the excluded issues and their reasons. With `--issues`, read each `not-found` number once with `gh issue view N --json state`: `Result: COMPLETE — every listed issue is already closed` when every listed number reads `CLOSED`, otherwise `Result: BLOCKED — no listed issue is runnable` |
| Every issue is excluded | The same, and `Decision:` names what unblocks each group (clarify, close, break the cycle) |
| `waves.py` exits 2 or 3 | Print its message and stop `BLOCKED`; the fix is a fresh triage update, or the corrected `--issues` or `--include` value that the message names |
| The request names issues, but not as a plain number list that is clearly the whole SCOPE ("start with #12", a range, a label, a milestone, "all except #7") | Ask once, before triage: which issue numbers, or the whole backlog? Never guess, never resolve a selector yourself, and never widen a list |
| `--issues` lists an issue that triage orders after an open issue outside the list | `waves.py` plans it and names it under *Not waited for*. Triage's `blocked_by` is mostly shared-file ordering, and the unlisted issue is not worked in this run, so no SESSION collides with it. A declared dependency (a `Depends on #N` or `Blocked by #N` line in the issue body) is still checked inside the SESSION: auto-pilot leaves that pull request open as `blocked_by_dependency` unless the repository sets `autopilot.respect_dependencies: false`, and a POLICY MERGE never overrides it. Never add the unlisted issue to the SCOPE yourself. Put each such issue under `Uncertainty:` |
| `--issues` lists a number that triage does not hold (closed, a pull request, a wrong number) | `waves.py` lists it as excluded (`not-found`) and plans the rest |
| A listed issue is blocked by a listed issue that is excluded | `waves.py` excludes it too and names the blocker. `Decision:` names the fix for the blocker, or the re-run without it in the list |
| `--include` names an issue that `--issues` does not list | `waves.py` exits 3. The user adds the issue to `--issues` or drops it from `--include` |
| The user invoked this skill with `--issues` and one issue | Run the plan as printed: one WAVE with one SESSION |
| An issue of the WAVE closed since triage | `waves.py --wave` reports it `dropped`; record it and go on |
| A blocker is still open at the WAVE's gate | `waves.py --wave` reports the issue `held`; never run it in this WAVE or a later one of this run |
| A SLOT is `in use`, `locked`, `dirty`, `unpushed`, `foreign` or `diverged` | Skip it and try the next index. Name it and its class in the WAVE report. For `in use` and `locked`, tell the user which file marks it (`.git/ira-in-use`, `.idd/run.lock`): they delete it once no agent works in that SLOT. This skill never does |
| No usable SLOT, or no free column | Stop the WAVE loop with the *No usable SLOT* block below |
| A worker start exits 3 (a dialog at boot) | Focus the block and tell the user. A new SLOT asks for folder trust once. Continue when `agent.py get` shows the worker ready |
| A worker start fails for another reason | Stop the WAVE before any dispatch, close nothing, and report the start's message |
| A worker is `blocked` mid-run (permission, question, auth) | Focus it, tell the user, keep waiting for the others. Its SESSION goes on after the user answers. Never type into it |
| A worker is idle with no result file | It ended a turn early. Wait; after two idle cycles send the one continue prompt from sub-step 4.5. Never close its block |
| A worker keeps asking for permission | The inherited launch profile has no permission bypass. Tell the user; they choose to answer each prompt or to restart the run from an agent with the autonomy they want |
| A worker `exited` or is `unverifiable` | Capture its screen as rex-agent directs, mark the SESSION `lost`, read its issues from GitHub, leave its block and SLOT alone |
| A SESSION exceeds `--session-minutes` | Mark it `timed_out`, leave the worker running and its SLOT marked, read its issues from GitHub. The live gate holds every issue it blocks |
| `merge.lock` is left behind in `run_dir` | Sub-step 4.7 removes it once its owner's SESSION is finished or its worker process is gone. While the owner may still be merging, leave it |
| The result file is missing or invalid | The SESSION is not finished. Its issues are `unknown` unless GitHub settles them: a `MERGED` pull request and a `CLOSED` issue are `merged` |
| A SESSION reports `not reached` | auto-pilot's own iteration or runtime limit ended it early. LEDGER `no_pr`; a later run that covers the issue picks it up |
| A result says merged but GitHub shows the pull request `OPEN` | LEDGER `unknown`; put both facts under `Uncertainty:` |
| Tests need local files (`.env`, installed dependencies) | The clone has tracked files only. The worker installs documented dependencies itself. For secrets it reports `failed`; tell the user to copy the file into each SLOT once, then re-run: SLOTS persist |
| Two SESSIONS touched one file after all | The second pull request shows a merge conflict and stays `left_open`; never resolve it from the root block. A later run that covers the issue picks it up |
| The sensitive-change gate stopped a resolve | No pull request exists, so no POLICY MERGE applies. LEDGER `no_pr`; `Decision:` names `/issue-resolver N` run interactively |
| `asm` is missing, or an acquire fails | Stop before the repo sync with the preflight's message; nothing was changed |
| The user interrupts the run | Stop dispatching. Leave running workers and their SLOT markers alone, read every started issue from GitHub once, release the lease, and print the final report as `PARTIAL` with later WAVES `not_started` |
| Your own context fills up | Follow rex-agent's HANDOFF at a WAVE boundary (sub-steps 4.1 and 4.7), never inside the wait loop. Put `run_dir` in the brief |

## Launch-gate config checks

Step 3 runs both on the config of `origin/$base`, with auto-pilot's own config script: `cfg="$auto_pilot_dir/references/scripts/gi-config.py"`. Read its stdout only; warnings go to stderr.

**Merge mode.**

1. `python3 "$cfg" --ref "origin/$base" --key autopilot.mode` must print `"balanced"`.
2. If the script is absent or exits 2 or 4, read `autopilot.mode` in `git show "origin/$base:.idd.yml"` instead. A missing file or key means `balanced`.
3. Read the `autopilot:` section of that same file. If it sets `auto_merge` and does not set `mode`, the mode is not `balanced`: auto-pilot runs that legacy key as another mode.
4. On any value but `balanced`, the legacy case, or exit 3: stop with the *Merge mode* block below.

**CI is reviewed.** Skip this check when `--require-ci` or `--strict` is set.

1. Run `python3 "$cfg" --ref "origin/$base" --key review.check_ci`.
2. If it prints `true`, add the *CI is reviewed* warning from `references/output-format.md` to the launch banner. auto-pilot's review will then treat a red or pending check as a finding, and no POLICY MERGE follows a review that is not clean.
3. Go on either way: the user decides at the launch question.

## Stop blocks

### Merge mode

```text
× Merge mode is {value}, not balanced

  This skill runs every session in balanced mode: a clean pull request
  merges and a partial one stays open. The config on origin/{base} sets
  {autopilot.mode: {value} | only the legacy autopilot.auto_merge key,
  which auto-pilot does not run as balanced}.

  To fix:  set autopilot.mode: balanced on {base} and push, or run
           /auto-pilot yourself to keep the configured mode.
```

### Rex terminal

```text
× Not a Rex terminal

  REX_BLOCK is empty, so this agent cannot identify its pane.

  To fix:  start this agent inside a Rex terminal and re-run, or run
           /issue-resolver-all --dry-run to see the plan here.
```

If `REX_BLOCK` is set but the live check fails, use this instead:

```text
× Cannot verify the Rex pane

  Reason:  {CLI error, invalid response, missing ID or mismatched ID}
  To fix:  check the Rex server and run rex --autostart=false whoami --json
           in the intended pane. Retry there or use /issue-resolver-all --dry-run.
```

### No usable SLOT

```text
× No usable session slot

  Examined:  {slot paths with their classes}
  Columns:   {open worker blocks from earlier waves}

  To fix:  finish or push the work in a listed slot, delete a stale
           marker or lock there, or close a block you no longer need,
           then re-run. This skill never cleans a slot.
```
