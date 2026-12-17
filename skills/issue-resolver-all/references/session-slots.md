# Session SLOTS

Read this in sub-step 4.2. A SLOT is a clone of the repository that one SESSION works in. auto-pilot needs its own checkout: it holds one run lock per checkout and switches that checkout to the base branch, so two SESSIONS can never share one, and a SESSION can never use the user's checkout.

SLOTS are reused across WAVES and across runs. That keeps the folder-trust answer and installed dependencies, so only a SLOT's first use costs setup.

## Paths

`sessions_dir` was set in Step 3. SLOT `i` is `$sessions_dir/slot-$i`. Read the remote once:

```bash
origin_url="$(git -C "$repo_root" remote get-url origin)"
```

## Pick the SLOTS for a WAVE

Examine `slot-1`, `slot-2`, … in order. Stop when you have one usable SLOT per SESSION, or after `slot-16`. Assign usable SLOTS to SESSIONS in SESSION order.

For each index, take the first row that matches:

| Check | Class | Action |
|---|---|---|
| The directory does not exist | `new` | *Create* |
| `$slot/.git/ira-in-use` exists | `in use` | Skip |
| `git -C "$slot" remote get-url origin` fails or differs from `$origin_url` | `foreign` | Skip |
| `$slot/.idd/run.lock` or `$slot/.gitissue/run.lock` exists | `locked` | Skip |
| `git -C "$slot" status --porcelain --untracked-files=no` prints a line | `dirty` | Skip |
| `git -C "$slot" log --branches --not --remotes --oneline -1` prints a line | `unpushed` | Skip |
| None of the above | `clean` | *Refresh* |

The `ira-in-use` marker is written in sub-step 4.3 and removed in 4.7 once the SESSION finished. A marker that is still there belongs to a worker that may be running, in this run or an earlier one.

Report every skipped SLOT in the WAVE report with its class. A skipped SLOT holds work or state this run does not own: leave every file in it as it is.

## Create

```bash
mkdir -p "$sessions_dir"
git clone --quiet --reference-if-able "$repo_root" --dissociate "$origin_url" "$slot"
for k in user.name user.email remote.origin.gh-resolved; do
  v="$(git -C "$repo_root" config --local --get "$k" 2>/dev/null)" && git -C "$slot" config "$k" "$v"
done
git -C "$slot" checkout --quiet -B "$base" "origin/$base"
```

The clone comes from the remote, so it holds no local branch of the user's checkout; `--reference-if-able` only speeds it up with objects already on disk. It has tracked files only. Files the repository ignores (`.env`, installed dependencies) are not there: see *Tests need local files* in `edge-cases.md`.

## Refresh

```bash
git -C "$slot" fetch --quiet --prune origin \
  && git -C "$slot" checkout --quiet "$base" \
  && git -C "$slot" merge --quiet --ff-only "origin/$base"
```

If any command fails, classify the SLOT `diverged` and skip it.

## Verify (after Create or Refresh)

A SLOT is usable only when all three hold:

1. `git -C "$slot" rev-parse --abbrev-ref HEAD` prints `$base`.
2. `git -C "$slot" rev-parse HEAD` equals `git -C "$slot" rev-parse "origin/$base"`.
3. `(cd "$slot" && gh repo view --json nameWithOwner --jq .nameWithOwner)` prints `$owner_repo`.

## Never

- Never run `git reset --hard`, `git clean`, `git stash drop` or `rm -rf` in or on a SLOT.
- Never delete a SLOT or `$sessions_dir`. To reclaim disk the user deletes the directory themselves.
- Never start two workers in one SLOT, and never start a worker in `$repo_root`.
- Never remove an `ira-in-use` marker for a SESSION that has not finished.
