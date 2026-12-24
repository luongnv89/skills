# Clean-up — design-optimizer

Follow it at every end of a run that created an output folder: `PASS`, `PARTIAL`, `BLOCKED` or a
user stop. Waiting for an answer at a gate is not an end.

**Kept.** Keep the output folder when it holds `design-optimization.md` or any file under `reports/`, and
always when the user chose the folder. Put its absolute path and `du -sh` size on the `Evidence:`
line. For the default folder, add that it is a temporary folder the system may clear, so reports
worth keeping should be copied out, and that the user can delete it once no apply is planned (apply reads its screenshots).

**Deleted.** When the run ended after intake with no `design-optimization.md` and nothing under `reports/`,
and the folder is the default one this run created, run this block with its path. Never run it with
a folder the user chose or one that holds a report:

```bash
# clean-up: design-optimizer/*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}/design-optimizer" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name '*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

**Older leftovers.** On a kept end, when `${TMPDIR:-/tmp}/design-optimizer/` exists, run the same block with `run_dir=""`: it deletes nothing
("check failed" is then expected) and only lists. Offer each listed folder that has no
`design-optimization.md` on the `Decision:` line, with its size, and say when it holds member reports; leave out the ones that hold a report. Delete
one only on the user's explicit yes, by running the block with that path as `run_dir`. A denied or
failed deletion is not tried another way: report the path and size.
