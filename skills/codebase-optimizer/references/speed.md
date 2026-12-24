# Task 1 — Speed (target: 100x)

Runs third, after deletion and the property tests. Every optimization goes through the change loop,
including its golden-output check (SKILL.md, Step 4).

## Baseline (Step 3, before any change)

Scenarios and golden outputs are recorded when Speed or Deletion is in scope; benchmark numbers only
when Speed is.

1. Pick 1–5 scenarios that represent the main execution paths: the CLI commands, request handlers or
   public functions users run most, an existing benchmark, or an end-to-end test's flow. Record why
   each was chosen.
2. Use the project's own benchmarks when they exist. Otherwise write a harness under `bench/` (or the
   ecosystem's convention, such as `benches/`) with frozen inputs: committed files, or a generator
   with a fixed seed. Size each input so one run takes at least 100 ms.
3. A new harness is the work branch's first commit, through the change loop. It adds files only, so
   the code under test is still the original code. Call it the **baseline commit**. Without a harness
   commit, the baseline commit is the original SHA.
4. Hash the inputs: `shasum -a 256 <input files> > "$RUN_DIR/bench-inputs.sha256"`.
5. Run each scenario twice and save its stdout, written files, exit code and stderr in
   `RUN_DIR/golden/<scenario>/`. If the two runs differ (timestamps, temp paths, unordered output),
   write the normalization that makes them equal (mask the field, sort the lines) to
   `RUN_DIR/golden/normalize.txt`, and apply it to every later comparison. Never normalize away a
   value the scenario exists to produce.
6. If Speed is in scope, measure: 2 warm-up runs, then at least 10 measured runs per scenario. Record
   the median, minimum and maximum, and the machine (OS, CPU model, core count). If max minus min
   exceeds 10% of the median, add 10 runs once (at most 20 measured runs per scenario). If it stays
   noisy, stop adding runs and say so under Uncertainty. Never wait or poll for machine load to drop.

## Profile, then optimize in order of measured impact

1. Profile each scenario at the baseline commit with the probed profiler. List the hotspots with their
   share of total time and their `path:line`.
2. Work the largest share first, climbing the speed ladder (`references/ambition.md`) when a kind
   of lever stops paying. Amdahl's law sets the ceiling: removing a hotspot that takes 40% of
   the time gives at most 1.67x overall. 100x needs at least 99% of the time removed, which usually
   means a different algorithm or no I/O on the path. Say so when the profile shows the floor.
3. Re-profile after each committed change, because the order of the remaining hotspots changes.

## Allowed levers (only these)

Algorithmic complexity · data structures · redundant I/O, allocations and recomputation · caching ·
batching · concurrency.

Not allowed: changing outputs, precision, ordering or error behavior; removing validation, features or
logging that callers can observe; changing benchmark inputs; compiler or runtime flags, runtime
upgrades, or different hardware.

Extra checks for two levers:

- **Caching** — the key covers every input the result depends on, invalidation is correct, memory is
  bounded, and nothing leaks between users or requests. A cache field added to a public dataclass or
  class must be keyword-only, `init=False`, or appended after every existing field, so the
  constructor's positional order is unchanged; `surface` fails otherwise. Appending is not enough
  when a dataclass subclasses the class: its fields follow the parent's, so a new parent field shifts
  them. Use keyword-only or `init=False` there.
- **Concurrency** — output order, the first error reported, when it is reported (streaming input fails
  as early as before) and shared-state safety stay the same. Run the suite twice for each concurrency
  change, because a race can pass once.

## Measure each change

For each change, run the hotspot's own benchmark (or its scenario) right before and right after the
change, on the same machine state and the same inputs. Record before, after and
`speedup = before / after` in the ledger and in the commit message.

## Overall speedup

Overall = (sum of the scenario medians at the baseline commit) / (the same sum at the final `HEAD`).
In Step 6:

1. Run `shasum -c "$RUN_DIR/bench-inputs.sha256"`. A mismatch voids every speed claim.
2. Create a worktree of the baseline commit at `RUN_DIR/wt-baseline` (reuse it if it exists), and build
   or install it from its own files.
3. Run each scenario once on each side and compare with the golden outputs, to prove each side runs
   its own code.
4. Measure both sides on the same machine, alternating worktree and `HEAD`: 10 runs each, one round.
   Apply the noise rule above once; keep the raw per-run times in `RUN_DIR/step6-bench.*`.
   Each side writes its output to one directory, emptied before every run outside the timed part.
   Never keep a copy per run: 40 copies of a 119 MB output are 4.6 GB.
5. When Step 6 passes, remove the worktree and the build output under RUN_DIR, never the repo's own.

Print the formula in the report.

## Stop condition

The profile work stops when the overall speedup reaches the target, or when every hotspot above 5% of
the remaining time was attempted with each applicable lever. With the target missed, or
when the user asked for a win hunt or lower cost, then run the win hunt (`references/win-hunt.md`) until two
rounds in a row find nothing. Before stopping below target, run the *what would it
take* pass (`references/ambition.md`). For each hotspot left, Blockers gives its share, what was
tried and the concrete reason, for example: "62% is network wait at `client.py:88`; requests are
already batched; one round trip per call remains".

Try each lever on a hotspot at most once; a reverted attempt is a Blockers line, not a reason to retry.
The one exception: after the *what would it take* pass builds the missing check a revert exposed,
retry that change once (`references/ambition.md`).
Once Step 6 starts, the change loop is closed: an idea found later goes under Blockers as a next step,
never a new commit.
