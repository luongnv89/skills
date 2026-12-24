# Clean-up of the work folder

Read this at Step 8 and at every early stop after Step 1 set `<work>`: BLOCKED, a declined
gate, a dry run, a failed push. Waiting for the user's answer is not an end. `<work>` holds the
staged content, the clone and `paths.txt`. If the run never created the folder, skip this.

Never clean the user's checkout: in an in-place run the workspace is not under `<work>`. The
run log in `.pages-publish/` stays, because it is the record of each step and gate answer: the
report's Log line gives its path, its `du -h` size (taken after the final row) and that reason, also
when the run stopped before `<work>` existed.

**Keep `<work>`** when it holds the only copy of something:

- a page the Text branch generated, and no push succeeded (a dry run included);
- a commit in `<work>/repo` that no remote has: `git -C <work>/repo log --oneline --branches --not --remotes` prints it.

Then run the block with `run_dir=""`, which deletes nothing and only lists older folders. Give
the path, its `du -sh` size and the reason in the report's Decision line. Otherwise set
`run_dir` to `<work>`:

```bash
# clean-up: github-pages-publish/*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}/github-pages-publish" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name '*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

Any other folder it lists is a leftover of an earlier run. Name each with its size in the Decision line and offer to delete it. Only on the user's yes, run the block again with that path as `run_dir`. If a deletion is refused or fails, do not try another way: report the path and size. Say
when one holds a commit that no remote has.
