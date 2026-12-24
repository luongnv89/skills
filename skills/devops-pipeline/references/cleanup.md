# Clean-up — devops-pipeline

Run this before the final report, at every end of a run that created a scratch folder, a trial
worktree or a test image, wrote a `<file>.bak` or ran a hook: `COMPLETE`, `PARTIAL`, `BLOCKED`, declined or stopped by the user.
Waiting for an answer, or for a CI run you still measure, is not an end. A run the user will resume
keeps everything and reports the paths and sizes. Skip each part the run did not use.

## 1. The CI minutes worktree

Once the pull request is ready, or the trials stopped. Run it from the user's repository:

```bash
wt="<the worktree path this run printed>"; unpushed=""
# Removed only when every commit is pushed. Never --force: git refuses a dirty tree.
if [ -d "$wt" ] && unpushed="$(git -C "$wt" log --oneline HEAD --not --remotes)" &&
  [ -z "$unpushed" ] && git worktree remove "$wt"; then
  echo "removed $wt"
else
  echo "kept $wt"; printf '%s\n' "$unpushed"; du -sh "$wt"
fi
```

If it prints `kept`, leave the worktree: name its path, its size and the unpushed commits, or git's
error. The branch `ci/minutes-<yyyymmdd>` always stays.

## 2. The Dockerfile check's images

`docker image rm` the two `devops-pipeline-check:<stamp>-…` tags this run built, by exact name, also
when the second build failed. Undo the test edit in the source file by hand, never with
`git restore`: the file may hold the user's own changes. The build cache is shared with the user's
other builds: never run `docker builder prune` or `docker system prune`; say that it stays, with that
reason and its size from `docker system df`.

## 3. The audit scratch folder

After its numbers are in the report. The worktree is never inside it.

```bash
# clean-up: devops-pipeline.*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/devops-pipeline.*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'devops-pipeline.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

## Older leftovers

Part 3's block does not match the worktree folders. List the ones idle for a day:

```bash
find "${TMPDIR:-/tmp}/" -mindepth 1 -maxdepth 1 -type d -name 'devops-pipeline-wt.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

List them with their sizes under `Decision:`: the folders both blocks print, worktrees on a
`ci/minutes-*` branch in `git worktree list` that this run did not add, and other
`devops-pipeline-check` tags in `docker image ls`. Delete one only on the user's explicit yes, the
same way as this run's own (an older scratch folder: the block again with that
path as `run_dir`). A `devops-pipeline-wt.*` folder may hold unpushed commits of another repository:
`rmdir` it when it is empty, else run part 1's block from the repository its `.git` file names. Never
`rm -rf` it.

A denied or failed deletion is not tried another way: report the path and size.

## Kept on purpose

Name each of these under `Evidence:` with its path, its `du -sh` size and the reason it stays:

- **Each `<file>.bak`** this run made: the user's rollback, kept until the user confirms the written
  result. Each `<hook>.legacy` that `pre-commit install` made: the user's own hook, which pre-commit
  still runs.
- **pre-commit's cache**, after any `pre-commit run`: `$PRE_COMMIT_HOME`, else `pre-commit` under
  `${XDG_CACHE_HOME:-$HOME/.cache}`. All the user's repositories share it, and the installed hooks
  reuse it. Never run `pre-commit clean` or `pre-commit gc`.
- **Any other cache a hook's tool filled**, in the repo (`.mypy_cache/`, `.ruff_cache/`) or shared (npm,
  Go, Cargo): the next hook run reuses it. Take the folder from the tool's cache setting or the
  default its `--help` shows; if the tool shows none, write `location unknown`.
