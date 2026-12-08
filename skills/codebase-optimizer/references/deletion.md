# Task 2 — Deletion (target: 50% of non-test lines)

Runs first of the four tasks. Every removal goes through the change loop (SKILL.md, Step 4),
including its golden-output check.

## The counting rule

`optimize_metrics.py loc` counts non-blank lines in tracked source files (programming-language
extensions only). It excludes test files and directories, test-runner config, benchmark directories
(`bench/`, `benches/`, `benchmark/`, `benchmarks/`) and `verification/` when they are the first
directory below the repo root (or below `--path`), vendored and build-output directories, and
generated files (by name, or a "generated" or "DO NOT EDIT" header). A nested product package such as
`src/pkg/verification/` is source. It prints a rule hash, and `excluded_source_dirs` names each
excluded benchmark or verification directory that holds source files.

- Use the same flags at the original SHA and at `HEAD` (`--exclude`, and `--path` for a
  directory-scoped run). A different rule hash means the two counts are not comparable.
- Achieved reduction is `(before - after) / before`, from the original SHA to the final `HEAD`.
  Lines that other tasks add (a cache, an index) count against it and get their own Deletions row.
- `loc --diff` lists files that moved out of the count (renamed to an excluded extension, moved under
  an excluded directory, given a generated header) as `reclassified, not a deletion`. Those lines are
  never deletions. Keep each file's classification stable instead.
- Inline test modules inside source files (Rust `#[cfg(test)]`) count as source lines. They are tests:
  never delete them.

## Never game the count

Do not reformat, join lines, minify, or strip docstrings and comments that are not commented-out
code. A line count lowered that way is not a deletion, and the change loop's commit message would
misstate why it is safe.

## Find candidates

Work from the largest expected win down:

| Category | How to find it |
|---|---|
| Dead code | the ecosystem's dead-code tool (vulture, knip, ts-prune, deadcode, staticcheck U1000, compiler warnings), then `git grep -n -w <name>` |
| Unused dependencies | deptry, knip or depcheck, cargo-machete or cargo-udeps, `go mod tidy -diff`; confirm with `git grep` for the import name |
| Duplicated logic | jscpd or PMD CPD, or the same shape in three or more places; consolidate it into one implementation |
| Unneeded abstractions | an interface with one implementation, a wrapper that only forwards, a factory with one product |
| Obsolete feature flags | a flag whose value is fixed in every config file and environment in the repo; keep only the live branch |
| Commented-out code | code inside comments (not prose, license headers or doc examples) |

## Justify every removal

Each removal names exactly one of these in its commit message and ledger row:

1. **No references** — the dead-code tool's finding plus `git grep -n -w <name>` with zero hits outside
   the removed region. Search for the name as a string too: reflection, `getattr`, dependency
   injection, templates, plugin registries, entry points and serializers reach code by name.
2. **A passing test suite** — valid only for a removal that keeps the code's job (consolidating
   duplicates, removing a forwarding layer), and only where the suite executes that code, as coverage
   or a named test shows. A suite that passes because no test runs the code justifies nothing.
3. **A coverage report showing the code is unreachable** — the code is unexecuted under the full suite
   and every scenario, and you state why no input reaches it. Coverage alone shows only what the suite
   did not run.

Commented-out code needs no tool: cite justification 1 ("commented out, no references").

## Never remove

- Public surface: exported or public symbols of a library, CLI flags and subcommands, HTTP routes,
  config keys, environment variables, file-format readers and writers, error types and messages.
  Zero references inside the repo says nothing about outside callers.
- Tests, test helpers, fixtures, and code referenced only by tests.
- Assertions, error handling, input validation, and defensive branches, even ones that look
  unreachable (hard rule). `guard` lists every removed assertion or error-handling line (handlers
  included: `except`, `catch`, `rescue`, `finally`, `ensure`, `recover(`); each one must sit
  inside code removed as dead, or inside a duplicate a consolidation removed while one shared copy
  of the same handler remains.
- Public signatures: `surface` fails on a removed or reordered positional parameter, a changed or
  removed default, or a new required parameter in an exported Python symbol, constructors inherited
  from bases in the repo included. A constructor that changes to or from one inherited from a base it
  cannot resolve (`Exception`, a library class) also fails; for a dataclass with such a base, only
  its own fields are checked. It lists removed exported
  symbols for review; each must be unexported, as above.
- Database migrations, license headers, and generated code the build regenerates.
- A feature flag or setting that users can set from outside the repo.

## Commit granularity

Make one logical removal per commit: one module, one dependency, or one consolidation. Several dead
private helpers in one module may share a commit when they share the same justification evidence.
If that commit fails a change-loop check, split it in halves and send each half through the loop.

Remove a dependency with the package manager's own command (`npm uninstall`, `uv remove`,
`poetry remove`, `cargo remove`, `go mod tidy`), so the manifest and the lockfile change together.
Its Deletions row shows `0 (dependency)`.

## Stop condition

Stop when the target is met, or when every remaining candidate was tried or ruled out with a reason.
