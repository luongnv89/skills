# Ambition: the what-would-it-take pass, the speed ladder, revert rate, IMPOSSIBLE.md

Read at Step 1 (when `IMPOSSIBLE.md` exists), at each `THROTTLE`, and before any task reaches its
done-when with its target missed. Source: Addy Osmani, "Your Ambition is your Agent's Bottleneck"
(2026, practitioner): production is cheap, so the limit is verifying the work. "Only add zeros as
fast as your checks can keep up."

## Two estimates

The targets are ambitious on purpose. A sense that the code "can't go much faster" or "is already
lean" is an estimate, yours and the model's, learned from human-paced work, and is not evidence. A target
counts as missed only when its task's stop condition is met **and** this pass found nothing left to
try. The hard rules still bind every attempt: ambition adds attempts and checks, never a relaxed check.

## What would it take (before a target is called missed)

When a task reaches its stop condition below its target:

1. Write one line per obstacle in `RUN_DIR/ambition-<task>.md`: "To get from <achieved> to <target>,
   it would take: <obstacle>". The obstacles are the hotspots left, the kept deletion candidates, the
   bugs with no verified test, and the UNRESOLVED invariants.
2. Tag each obstacle with exactly one kind:
   - **real**: a hard rule or observable behavior requires it ("durable writes need `fsync`", "the
     exported `Percentile` is public API").
   - **assumed**: a habit no hard rule requires ("the parser must stay recursive", "this module must
     stay a class", "a cache here can't be safe").
   - **missing check**: a bolder change was skipped or reverted because no check could prove it safe:
     no golden scenario covers the path, no property test pins the function, no benchmark isolates the
     hotspot, or no verifier is installed.
3. Act on the tag:
   - **assumed**: attempt the bolder change once, through the change loop.
   - **missing check**: build the check first. A new golden scenario, property test or benchmark adds
     files only and goes through the change loop as its own commit. Then retry the change once. This
     is the one retry the speed stop condition allows.
   - **real**: it goes to Blockers.
4. The task is done when every obstacle is tagged real or had its attempt. Each Blockers bullet starts
   with its tag (`references/report-template.md`).

A missing check that needs a tool the user did not approve at the gate stays a missing check: list
the tool, never install it.

## Speed ladder

The multipliers break at different points: 2x comes from trimming work (allocations, repeated calls),
5x from data structures and caching, 10x from a better algorithm, and 100x from not doing the work at
all (no I/O on the path, batching a whole path, precomputing). When two consecutive committed changes
on the top hotspot each gain less than 1.2x, stop repeating that kind of lever and try the next rung on
the same hotspot. The rungs are the allowed levers of `references/speed.md`, ordered; nothing outside
that list becomes allowed.

## Revert rate (the slop meter)

After every ledger row, run `python3 <skill dir>/scripts/optimize_metrics.py ledger --run-dir "$RUN_DIR"`.
It prints each task's attempts, commits, reverts and revert rate, and `THROTTLE` when at least 5 of
the task's last 10 attempts were reverted.

- **THROTTLE**: the task is adding changes faster than its checks can confirm them. The next attempt
  in that task is either a new check (golden scenario, property test, benchmark) or a change half the
  size of the last reverted one (fewer files, one function). Note which one in the ledger.
- The report's Summary and the final chat report's `Evidence:` give each task's revert rate.

## IMPOSSIBLE.md

A file at the repo root, left uncommitted like the report, and never cleared by this skill. It records
what this skill tried and could not do, so a later run (or a better model) retries it with a better
input or a better check.

```markdown
## <YYYY-MM-DD> · <task> · <target> · open
- Tried: <commit SHA, or "reverted: <what the change did>">, at <original short SHA>
- Context: <paths, hotspot share or candidate, the input or scenario>
- Failed check or blocker: <the check that failed, or the real constraint>
- Kind: real | missing check | throttle
- Next try: <the better input or the check to build first>
```

- **Step 7** appends one entry for each Blockers bullet tagged real or missing check, and one for
  each task that ended on `THROTTLE`. If the file exists, append. Never rewrite earlier entries.
- **Step 1**: when the file exists, list its `open` entries whose paths still exist. Each becomes the
  first candidate of its task, with its "Next try" applied, and the approval gate shows them. When a
  run reaches what an entry said it could not, change that entry's status word to
  `solved <YYYY-MM-DD>`; that is the only edit made to an old entry.
- Never commit it: the user decides. The final report says it was updated.
