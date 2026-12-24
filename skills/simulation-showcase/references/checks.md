# Checks

What the two scripts test, how to fix what they find, and what only you can see.

## What the scripts cover

`check_site.py` reads the files: home page contents and its one action, beat order, step targets, cues, label, dead controls, player loading, links and anchors, orphan pages, unfilled placeholders, false "no script" claims, gap markers.

`check_browser.mjs` plays the page in headless Chrome at 1440x900, 1280x720 and 390x844: first frame, pause, each step, width, first-screen fit, tapping a step, the end and Replay, page errors, then reduced motion, no JavaScript, and the width of every other page on a phone. It writes one screenshot per step and size, and one per passing state. It takes about a minute, and longer for a long last step.

Both exit 1 on a failure and 2 when they could not run. A check that did not run is untested, never passed. A PASS covers behavior, not looks: a form with its fields run together passes.

## Fixes

| Failure | Usual cause | Fix |
|---|---|---|
| the finished story showed before play | The script is deferred, bundled, or below the stage | Load it in `<head>`, not deferred |
| page is wider than the window | A grid column without `minmax(0, 1fr)`, or a fixed width in a scene | Restore the `keep` rules; use `max-width` and wrapping |
| stage content is too wide | A long unbroken value, or a `<pre>` in an app scene | `overflow-wrap: anywhere`, or show a shorter part |
| the install command is cut off | `white-space: nowrap` or `pre` on it | Let it wrap |
| each part fits the stage (WARN) | One block taller than the stage, usually on the phone | Show fewer rows, or split the scene |
| the simulation does not fit the first screen | A long headline or step texts | Shorten the words first, then the type size |
| the newest line is out of view | A tall block after the live cue, in the same scene | Split the scene in two |
| step N is not marked as current | A beat with no time: no cue, or two beats out of order | Give every beat a cue |
| N of M lines are visible (no JavaScript) | CSS hides cues or scenes without `.js` in front | Scope the rule to `.js` |
| the player did not start | A step links to an id that is not a scene | Read the page error printed with it |
| story runs longer than 60 s | The capture was not cut | `story.md` → *Shorten the capture* |

After two rounds on the same failure, stop, report it, and deliver `PARTIAL`.

## Look at the screenshots

Open every step and passing state at desktop and phone size, plus `reduced-motion.png` and `no-javascript.png`. The scripts cannot judge these:

- Without the step texts, would a stranger understand what went wrong in step 1?
- Is the failure the first thing you see in step 1, and the result in step 4?
- Is anything on the stage cut off, overlapping, too small to read on the phone, or too pale to read?
- Does the app on the stage look like the real app?
- Is the space around the stage empty because the page is calm, or because something is missing?

Then compare the stage with the raw capture line by line. Every line is in the capture or a named document, and the order is the same.

## Clean-up

Before the Final Report, at every end of a run that made the run folder: `COMPLETE`, `PARTIAL`, `BLOCKED` or a user stop. Waiting for an answer is not an end. First stop each stand-in server this run started, by its process id.

**Keep the run folder** when a browser check still fails: the screenshots and the capture show what went wrong. Run the block with `run_dir=""`, which deletes nothing and only lists older folders, and give the folder's path, its `du -sh` size and the reason under `Decision:`. A screenshot folder the user named is theirs: never delete it.

```bash
# clean-up: simulation-showcase.*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/simulation-showcase.*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'simulation-showcase.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

Any other folder it lists is a leftover of an earlier run. Name each with its size under `Decision:` and offer to delete it. Only on the user's yes, run the block again with that path as `run_dir`.

A killed `check_browser.mjs` also leaves its Chrome profile (`showcase-chrome-*`), and a run without `--out` its screenshots (`showcase-shots-*`). List those too:

```bash
# Older leftovers, idle for a day: listed only.
find "${TMPDIR:-/tmp}/" -mindepth 1 -maxdepth 1 -type d \( -name 'showcase-chrome-*' -o -name 'showcase-shots-*' \) -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

Offer them under `Decision:` in the same way. The clean-up block refuses these names: on the user's yes, delete only that exact path. If any deletion is refused or fails, do not try another way: report the path and size.
