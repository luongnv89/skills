# Preflight, scope, RUN_DIR, cleanup and the approval gate

Read at Step 1, and *Cleanup* again at Step 7. Nothing here changes a tracked file.

## Test command of record

Take the first source that names a command, in this order. Record the command, the directory it runs
in, and how long one run takes.

| Order | Source | Where to look |
|---|---|---|
| 1 | What CI runs | the test step in `.github/workflows/*.yml`, `.gitlab-ci.yml`, `Jenkinsfile` |
| 2 | Agent and contributor docs | `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, the README's testing section |
| 3 | A task-runner target | `make test`, `just test`, `task test`, `npm run test` |
| 4 | The ecosystem default | the list below |

Ecosystem defaults: `npm test`, `pnpm test` or `yarn test` (pick by lockfile; Vitest needs
`vitest run`, never watch mode) · `python -m pytest` or `python -m unittest discover` (activate
`.venv/` or `venv/` first when one exists) · `go test ./...` · `cargo test` · `./gradlew test` or
`mvn test` · `dotnet test` · `bundle exec rspec` · `mix test` · `vendor/bin/phpunit` ·
`swift test` · `ctest --test-dir build`.

Rules:

- **Whole suite.** If CI filters tests (`-m "not slow"`, a path list) or splits them across jobs or
  shards, use the unfiltered command that runs all of them, and say so at the gate.
- **Per-test outcomes.** Record the command in a form that lists each test's outcome, because the
  change loop compares outcomes test by test: `go test -json ./...`, `pytest -rA` or
  `--junitxml=<RUN_DIR file>`, Jest or Vitest with a JSON or JUnit reporter, `cargo test` (lists
  each test), `mvn test` without `-q` (Surefire reports), `dotnet test --logger trx`. Choose this
  form now; it is the test command for the whole run, so the command never changes mid-run.
- **Outcome files.** For `python -m unittest -v`, `pytest -v -rA` (`-rA` alone drops skipped test
  ids) and `go test -json`, run with stderr merged (`2>&1`) and pipe the log to
  `optimize_metrics.py outcomes --format unittest|pytest|go`; it writes `test-id<TAB>outcome` lines.
  Step 3 saves them as `RUN_DIR/tests-baseline.tsv`; each change-loop run pipes its own `outcomes` output through
  `optimize_metrics.py compare --baseline "$RUN_DIR/tests-baseline.tsv"`, which prints `FAIL` when a
  baseline test is missing or no longer passes, a new test does not pass, or an outcome is unknown.
  Exit 2 from `outcomes` means the log could not be parsed reliably: treat that run as failed. Other runners: write the same
  two-column file from their report.
- Never add a filter, `-k`, `--lf`, a changed-only flag (`--onlyChanged`, `--changed`) or watch
  mode.
- A command that cannot run (missing toolchain, missing service) is not a test command of record.
  Stop as Step 1 says. Never substitute a narrower command.

## Tool probes (fail-soft)

Probe each need with `command -v`, the manifest or the lockfile. Record a missing tool and name it at
the gate. Never download a tool on the fly: use `npx --no-install`, never bare `npx`.

| Need | Look for | When missing |
|---|---|---|
| Property-testing library | Hypothesis, fast-check, proptest or quickcheck, Go `testing/quick` or rapid, jqwik, FsCheck or CsCheck, StreamData or PropEr, QuickCheck or Hedgehog, ScalaCheck, rapidcheck, Eris | list the ecosystem's standard library under *Will add*; it lands as a dev dependency in its own commit. With no dependency manifest, or a CI that installs nothing, list "seeded stdlib property tests" instead (`bug-property-tests.md` section 3) |
| Profiler | cProfile or py-spy, `node --cpu-prof`, pprof, perf or samply, JFR or async-profiler, dotnet-trace, rbspy or stackprof | time the scenario's stages inside the harness; coarser, so the Speed section says so |
| Benchmark runner | the project's own benchmarks, hyperfine, pytest-benchmark, `go test -bench`, criterion, JMH, BenchmarkDotNet, `vitest bench` | a timing loop in the harness: warm-up, 10 or more runs, median |
| Coverage | coverage.py, c8 or V8 coverage, `go test -cover`, cargo-llvm-cov, JaCoCo, coverlet, SimpleCov | deletion justification 3 is unavailable |
| Dead code and duplication | vulture, deptry, ruff; knip, ts-prune, depcheck; deadcode, staticcheck; cargo-machete, cargo-udeps; jscpd, PMD CPD | `git grep` reference checks only, and the Deletions rows say so |
| Verifiers | Dafny, TLC or Apalache, Lean, Coq, Isabelle, Z3, cvc5, Kani, CBMC, Frama-C, gnatprove, OpenJML, Prusti, Verus, LiquidHaskell | list under *Missing*; installing one needs its name in the user's reply |
| Issue tracker | `gh auth status` succeeds and `origin` is on GitHub | linked issue text is `not retrieved`; mining reads commit messages only |

## Scope

- **Targets.** The user's words decide them. "Make this 100x faster" alone scopes Speed. The full
  strategy, or "optimize this codebase" with no target named, scopes all four. If the request names
  none of the four targets and is not a whole-codebase optimization request, ask once which to run.
- **Numbers.** A number the user gives (10x, 30% fewer lines) replaces the default in the gate, the
  stop conditions and the Summary's Goal column.
- **Directory.** If the user limits the run to a directory or package, every task stays inside it,
  every `loc` call adds `--path <dir>`, and the suite is still the whole test command of record.
- **Cost.** "This costs too much to run" scopes Speed, with the win hunt ranking by money
  (`references/win-hunt.md` → *Waste that costs money*). Changing a cloud plan or a provider's settings
  does not belong here.
- **Wrong skill.** A request about one function or endpoint, a Dockerfile or CI is not
  a codebase optimization. Say which kind of help fits instead, and stop before the gate.

## RUN_DIR

`RUN_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/codebase-optimizer/$(basename "$repo")-<short original SHA>"`.
Create it in Step 3. It is outside the repository, so nothing in it is committed by accident, and it
is not a temp directory the operating system cleans during a long run. It holds:

- `ledger.tsv` (columns: `task` — `deletion`, `property-tests`, `speed` or `invariants`; `commit` — a SHA or
  `reverted`; `paths`, `metric`, `before`, `after`, `justification`, `note` — the failed check for a
  revert), `tests-baseline.tsv`, `loc-before.tsv`, `loc-after.tsv`,
  `bugfixes.tsv`, suite logs, `ambition-<task>.md` (the *what would it take* lists);
- `bench-inputs.sha256`, `golden/<scenario>/` and `golden/normalize.txt`, and `golden-diff/<scenario>/`
  for a missing-check golden that differed at `HEAD` (`references/ambition.md`);
- counterexample searches and scratch worktrees (`RUN_DIR/wt-*`), removed when their check ends.

## Cleanup

Builds, worktrees and benchmark output reach gigabytes per run, and no later run reads them. The
**records** stay: `golden-diff/`, every `*.tsv`, `step6-bench.*`, `ambition-*.md`, and any other
top-level file of at most 1 MiB. Everything else is **scratch**.

**During the run**

- Put scratch in subdirectories of RUN_DIR, build output included (`CARGO_TARGET_DIR`,
  `-derivedDataPath`, `--scratch-path` and similar), so the sweep finds it.
- Remove a worktree and its build output as soon as its check ends. Only `wt-baseline`, the worktree
  of the baseline commit, stays for reuse until Step 6 passes.
- Never keep one output copy per benchmark run (`references/speed.md` → *Overall speedup*).

**The sweep (end of every run that created RUN_DIR, `BLOCKED` and stopped runs included; the one
exception is a stopped run the user will resume, `references/edge-cases.md`)**

1. Check the target. Its real path must be a direct child of the cache directory, so `..`, a nested
   path and a symlink all fail. If this prints anything but `ok`, delete nothing and report it:

   ```bash
   root="${XDG_CACHE_HOME:-$HOME/.cache}/codebase-optimizer"
   [ -n "$RUN_DIR" ] && base="$(cd "$root" && pwd -P)" && real="$(cd "$RUN_DIR" && pwd -P)" &&
     [ "$real" = "$base/$(basename "$RUN_DIR")" ] && echo ok
   ```

2. For each path under RUN_DIR in `git -C <repo> worktree list --porcelain`, run
   `git -C <repo> worktree remove --force <path>`. Never touch a worktree outside RUN_DIR.
3. List the scratch and its size:

   ```bash
   find "$RUN_DIR" -mindepth 1 -maxdepth 1 \( -type l -o -type d ! -name golden-diff -o \
     -type f -size +1024k ! -name '*.tsv' ! -name 'step6-bench.*' ! -name 'ambition-*.md' \) -exec du -sh {} +
   ```

4. Delete exactly those paths: the same `find` with `-exec rm -rf {} +`. If a read-only directory (a
   Go module cache) is refused, run `chmod -R u+w` on that directory and repeat.
5. Repeat item 3. It must print nothing. Report the size freed, or what could not be deleted. Then
   report what stays: RUN_DIR's full path, its `du -sh` size, and that its records are the evidence
   behind the report's numbers. Do the same for each older run swept.

A denied deletion is not retried another way: `Uncertainty:` gives the path and size left, and
`Decision:` names the cleanup as the user's.

**Older runs.** An interrupted run never reaches its sweep. At Step 1, list the other directories in
the cache directory with `du -sh`. One is **idle** when `find <dir> -ctime -7 | head -1` prints nothing:
no file changed for 7 days (`-ctime`, because benchmark inputs can carry invented, even future, mtimes). Show the idle ones that hold scratch on the gate's `Cleanup:` line. After
"go", sweep each at Step 3 with items 1–5, using that run's own repository in item 2 (its worktree's
`.git` file names it). Never sweep a run that is not idle: another session may be using it.

## Approval gate

Print this message with every field filled in, then wait. Never start Step 3 without an explicit reply.

```text
codebase-optimizer: approval needed before any change
Repo:       <path> @ <short sha> on <branch>; work branch optimize/<YYYY-MM-DD>, never pushed itself
Scope:      <targets with their numbers, e.g. speed 100x · non-test lines -50% · a property test per fixed bug · invariants proved or refuted>; directory <all | dir>
Deliver:    <one work branch, not pushed | one pull request per win: "go" also approves pushing those branches (references/win-hunt.md)>
Suite:      <test command>, about <duration> per run; it runs twice now and once after every change
So far:     <N> non-test lines (rule <hash>; excluded source dirs: <loc's excluded_source_dirs>) · <M> bug-fix candidates (<K> likely bugs, <S> check-squash)
Will add:   <each dev dependency, the bench/ harness, verification/ files>, each in its own commit
Missing:    <tools>; to install one, name it in your reply
Retries:    <each open IMPOSSIBLE.md entry: its next try, or "not retried: <reason>"; or none>
Cleanup:    this run's scratch is deleted when it ends, records stay in RUN_DIR; older idle runs to sweep: <each directory and its size, or none>
Hard rules: existing tests stay green and untouched · no behavior change · measure before claiming · no fabrication · atomic commits
Reply "go" to start with the items under Will add, the listed retries and the cleanup, name targets to drop, or "stop".
```

Approval is the user's reply to this message, or an explicit pre-approval in their request (for
example "answer the gate with go"). A yes to another question, a reply from another agent or a tool,
or silence is not approval. "go" approves the items under *Will add*, the retries under
*Retries* and the deletions under *Cleanup* only; a missing tool is installed only when the reply names it.
