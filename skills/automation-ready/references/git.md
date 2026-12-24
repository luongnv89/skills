# Git: sync, run branch, snapshots, step commits and clean-up

Run every command from the repo root. `<run folder>` is the literal path Step 3 printed.

## Repo Sync

Once, after the menu reply and before the first step, on the starting branch. Skip it, and record `sync: skipped (<reason>)`, when the survey printed `origin=no` or `upstream=none`: the menu said so.

```bash
stashed=0; pop_rc=0
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  git stash push -m "automation-ready pre-sync" && stashed=1
fi
git pull --rebase; rc=$?
if [ "$rc" -ne 0 ] && { [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; }; then
  git rebase --abort
fi
if [ "$stashed" = 1 ]; then git stash pop --index; pop_rc=$?; fi
echo "sync_rc=$rc stashed=$stashed pop_rc=$pop_rc"
```

1. `pop_rc` is not 0 → stop and ask the user. The stash still holds their work: never drop it.
2. `sync_rc` is not 0 → stop and ask the user whether to continue without the sync.
3. Take the pre-run snapshot only after this block, so it lists the work the pop restored.

## Run branch

Every run that selected a layer works on a new local branch, made from HEAD after the sync:

```bash
name="chore/automation-ready-$(date +%Y%m%d)"; n=1; b="$name"
while git show-ref --verify --quiet "refs/heads/$b"; do n=$((n + 1)); b="$name-$n"; done
git switch -c "$b" && echo "run_branch=$b"
```

Uncommitted work moves with the switch and stays on the pre-run list. The run branch has no copy on origin, so a skill's own pull would fail. The menu says so, and the user's reply approves skipping every skill's Repo Sync for this run (`handoff.md` → *Context lines*). The run never pushes the branch.

## Snapshots

Take `pre-run` before the first step, then `before-<k>` and `after-<k>` around each step:

```bash
d="<run folder>"; out="$d/<name>.txt"
{ git rev-parse --verify -q HEAD || echo NO_HEAD
  echo "stashes=$(git stash list | wc -l | tr -d ' ')"
  { git -c core.quotePath=false diff --name-only --no-renames HEAD
    git -c core.quotePath=false ls-files -o --exclude-standard; } | sort -u |
  while IFS= read -r f; do
    if [ -f "$f" ]; then printf '%s\t%s\n' "$(git hash-object -- "$f")" "$f"; else printf 'deleted\t%s\n' "$f"; fi
  done; } > "$out"
```

Line 1 is HEAD, line 2 the stash count, and every other line a changed, new or deleted path with its content hash.

## Step files

After step `<k>`:

```bash
d="<run folder>"; k=<k>
tail -n +3 "$d/before-$k.txt" | sort > "$d/b$k"; tail -n +3 "$d/after-$k.txt" | sort > "$d/a$k"
tail -n +3 "$d/pre-run.txt" | cut -f2 | sort -u > "$d/pre-paths.txt"
comm -13 "$d/b$k" "$d/a$k" | cut -f2 | sort -u > "$d/files-$k.txt"
comm -23 <(cut -f2 "$d/b$k" | sort -u) <(cut -f2 "$d/a$k" | sort -u) > "$d/vanished-$k.txt"
grep -vxFf "$d/pre-paths.txt" "$d/files-$k.txt" | grep -Ev '\.(bak|orig)$' > "$d/commit-$k.txt"
cat "$d/files-$k.txt" "$d/vanished-$k.txt" | grep -xFf "$d/pre-paths.txt" > "$d/touched-$k.txt"
sed -n 2p "$d/before-$k.txt"; sed -n 2p "$d/after-$k.txt"
git log --oneline "$(head -1 "$d/before-$k.txt")..$(head -1 "$d/after-$k.txt")"
```

- `files-<k>.txt`: paths the step created, changed or deleted.
- `vanished-<k>.txt`: paths that were uncommitted before the step and are clean after it: the skill committed them, restored them, or stashed them.
- `commit-<k>.txt`: the step files a step commit may include. Paths that held uncommitted work before the run, and `.bak` or `.orig` backups, never go in.
- `touched-<k>.txt`: uncommitted work from before the run that the step changed or made vanish. Report each path; it never goes in a commit.
- The two `stashes=` lines: a higher count after the step means a skill left a stash. Tell the user before the next step; never pop or drop it for them.
- The `git log` lines: commits the skill made itself (`test-coverage` with `commit` on). Report them; never commit those files again.

## Step commit

Only when the reply turned `commit` on, the step did not end `BLOCKED` or stopped, and `commit-<k>.txt` is not empty. Never for layer 5: `test-coverage` commits its own tests.

1. If `commit-<k>.txt` holds paths the skill's final report does not name as written (a formatter's rewrites, generated files), print them and ask the user to confirm: commit all, commit only the named paths (rewrite `commit-<k>.txt`), or skip this commit.
2. Stage and commit exactly the listed paths. `:(literal)` keeps glob characters in file names literal without changing how the hooks read pathspecs:

```bash
d="<run folder>"; k=<k>; : > "$d/add-$k"; : > "$d/rm-$k"; : > "$d/spec-$k"
while IFS= read -r f; do
  if [ -e "$f" ]; then printf ':(literal)%s\n' "$f" >> "$d/add-$k"; else printf ':(literal)%s\n' "$f" >> "$d/rm-$k"; fi
  printf ':(literal)%s\n' "$f" >> "$d/spec-$k"
done < "$d/commit-$k.txt"
[ -s "$d/add-$k" ] && git add --pathspec-from-file="$d/add-$k"
[ -s "$d/rm-$k" ] && git rm --cached --quiet --ignore-unmatch --pathspec-from-file="$d/rm-$k"
git commit -m "<subject>" -m "<body>" --pathspec-from-file="$d/spec-$k"
```

A commit given paths commits only those paths, so anything else the user had staged stays staged and out of it.

| Layer | Subject |
|---|---|
| 1 | `ci: add pre-commit hooks and CI quality gates` (status `ready`: `ci: tune pre-commit hooks and CI quality gates`) |
| 2 | `ci: add static analysis (<categories the step added>)` |
| 3 | `test: add verify skill and feature map` (status `stale` or `ready`: `test: update verify skill and feature map`) |
| 4 | `docs: add AGENTS.md agent instructions` (an existing file: `docs: update AGENTS.md agent instructions`) |
| 6 | `docs: add open-source community files` (status `ready`: `docs: update open-source community files`) |
| 7 | `chore: add .idd.yml IDD config` (an existing config: `chore: update .idd.yml IDD config`) |

The body is one line: `Step <k> of an automation-ready run, made by <skill>.` Add no trailer lines.

The commit runs the repo's hooks, including any the run just installed:

1. The commit failed and a fresh snapshot differs from `after-<k>` only in paths listed in `commit-<k>.txt` (a hook rewrote them) → run the commands of item 2 again, once.
2. Any other failure → print the hook id and the last lines of its output, then unstage the step's paths: `git restore --staged --pathspec-from-file="<run folder>/spec-<k>"`. Ask one question: fix it now (propose the fix, apply it after the user approves, then commit again), leave this step uncommitted and continue, or stop.
3. A step left uncommitted that includes hook config (`.pre-commit-config.yaml`, `lefthook.yml`, `.husky/`) → turn `commit` off for the rest of the run and say why: every later commit would fail on unstaged hook config.
4. Never pass `--no-verify`, and never change hook config or skip a hook to make a commit pass.

## With `commit` off

Make no commit, and the handoff tells `test-coverage` to leave its tests uncommitted. The final report's Decision lists one drafted commit per step: the subject from the table (layer 5: `test: add unit tests for untested branches`, with the coverage before → after in the body) and the paths in `commit-<k>.txt`. A path changed by several steps goes in the first of those steps' commits, marked "(also changed by step <j>)". If the user replies `commit`, make the drafted commits in step order with the commands above, each list minus the paths an earlier commit took.

## Clean-up

Before the final report, at every end of a run that created the run folder: finished, `BLOCKED`, a failed hook, or a user stop. Waiting for a reply is not an end.

**Keep the folder** when the final report lists drafted commits: `commit-<k>.txt` in it builds them. Run the block with `run_dir=""`, which deletes nothing and only lists older folders. Give the folder's path and its `du -sh` size in Decision, and say it stays until the user replies. Once those commits are made or declined, run the block with its path.

```bash
# clean-up: automation-ready.*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/automation-ready.*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'automation-ready.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

Any other folder it lists is a leftover of an earlier run. Name each with its size in Decision and offer to delete it. Only on the user's yes, run the block again with that path as `run_dir`. If a deletion is refused or fails, do not try another way: report the path and size.
