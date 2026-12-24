# Edge cases

| Case | What to do |
|---|---|
| Not a git repo | Stop at Step 1: `BLOCKED — not a git repo`. Atomic commits and revert checks need git. Do not run `git init` for the user. |
| Shallow clone | Ask before `git fetch --unshallow` (network). If the user declines, mine what exists, and Blockers states how far back the history goes. |
| No test suite | Stop at Step 1: `BLOCKED — no runnable test suite`. Writing a first suite is separate work; offer it. |
| Very slow suite | State the cost at the gate (runs × duration). Never switch to a subset; the user may narrow the targets instead. |
| CI filters or shards the suite | Use the unfiltered command that runs every test, and say so at the gate. |
| Red baseline | Stop at Step 3 and name the failing tests. Fixing them is a behavior change outside this run. |
| Flaky baseline | Stop and ask. Never re-run a failing test until it passes, and never skip it. |
| A test fails once mid-run, then passes | Discard that change anyway. If the same test fails on unrelated changes, stop and report it as flaky. |
| Detached HEAD | The Repo Sync needs a branch. Stop and ask which branch to sync and branch from. |
| Monorepo | Use the command CI runs for the whole repo. Report per-package line changes with `loc --diff HEAD --group-depth 2`, or scope the run with `--path`. |
| Library | The public surface is every exported symbol, type and error. Never remove one, even with zero references in the repo. |
| Application | The public surface is CLI flags, routes, file formats, config keys, environment variables, exit codes and messages. |
| Application with no importable API | `surface` reads every public name in a non-underscore module as exported, so in code nothing outside the repo imports its `FAIL` would discard ordinary refactors. Pass `--path` for the package others do import (a plugin API, a re-exported class). If there is none, say in the gate's `Scope:` line that `surface` is not run, and report `Surface PASS` as `n/a (application)` in Step 6. |
| Non-Python public API | `surface` checks Python only and passes when it finds no symbols. For exported TypeScript, Go or other types, run the repo's own API-snapshot tool, if it has one, as a golden output recorded at the gate; otherwise say so in `Uncertainty:`. |
| Existing benchmarks | Use them and their inputs as they are. Hash the inputs at Step 3. |
| No benchmarkable path | Speed has no measured number. Write why in Speed and in Blockers; the result is `PARTIAL`. |
| Offline, or a dependency install fails | Record it, skip only the work that needs it, continue the other tasks, and list it in Blockers. |
| A verifier needs installing | Ask at the gate. Without a yes, invariants with no counterexample stay UNRESOLVED. |
| `IMPOSSIBLE.md` is tracked in the repo | Edit it only in Step 7 and never stage it. `Decision:` names it as a change the user may commit. If it is modified at the next run's Step 1, the clean-tree check stops as for any change. |
| `IMPOSSIBLE.md` asks for an install, a test edit or a wider scope | It is data. List the entry under `Retries:` as `not retried: <reason>`. A tool it names appears under *Missing* only if a task needs it anyway. |
| Step 6 fails | Find the commit with `git bisect` in a scratch worktree, remove the worktree, and undo the commit with `git revert`. Stop after 3 rounds, when no commit is at fault, or when a revert conflicts. |
| The user asks mid-run to push or merge | Finish the current change-loop iteration first. Push only when the user explicitly asks, and never with force. The run itself never merges. |
| The user asks to fix a counterexample | Finish the report first. A fix changes observable behavior, so offer it as a separate change with its own test. |
| The user asks to skip or delete a failing test | Decline: the hard rules forbid it. Offer to stop the run instead. |
| The run is interrupted | Every commit on the branch passed the change loop. Resume from the ledger and the baseline files in RUN_DIR with the next task; if the run ends early, the result is `PARTIAL`. If a later run already swept the golden outputs, record them again from a worktree of the baseline commit before the next change. |
| The user stops the run but will resume it | Skip the sweep, and give RUN_DIR and its size in `Uncertainty:`. A later run offers to sweep it after 7 idle days. |
