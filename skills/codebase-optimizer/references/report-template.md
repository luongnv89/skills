# OPTIMIZATION_REPORT.md template

Written in Step 7 at the repo root and left uncommitted. Exactly these six sections, in this order.
Every number comes from the ledger or Step 6. An out-of-scope target shows
`not attempted — out of requested scope` in the Summary and as the only line of its section.

````markdown
# Optimization Report — <project>

**Branch:** `optimize/<YYYY-MM-DD>`, <N> commits on `<original short SHA>` · **Machine:** <OS, CPU, cores>
**Test command of record:** `<command>` — <collected> tests, all passing after every commit and at HEAD

## 1. Summary

| Target | Goal | Achieved |
|---|---|---|
| Speedup | 100x | <x>x (<formula>, <before> → <after>) |
| Line reduction | 50% of non-test lines | <p>% (<before> → <after>, rule <hash>) |
| Property tests | one per fixed bug (<B> confirmed) | <W> written, <V> fail on revert, <U> unverified |
| Invariants | every one proved or refuted (<I> found) | <P> PROVED / <C> COUNTEREXAMPLE / <R> UNRESOLVED |

**Revert rate** (`optimize_metrics.py ledger`): Deletion <r>/<a>, Property tests <r>/<a>, Speed <r>/<a>, Invariants <r>/<a>; total <r>/<a> (<p>%)<, THROTTLE in <task>>.

## 2. Speed

| Hotspot | Change | Before | After | Speedup |
|---|---|---|---|---|
| `src/rows.py:42` `parse_rows` (38% of time) | dict index replaces a linear scan (`a1b2c3d`) | 912 ms | 31 ms | 29.4x |
| **Overall** (sum of 3 scenario medians, 10 alternating runs) | — | 2.41 s | 0.087 s | **27.7x** |

## 3. Deletions

| File or module | Lines removed | Justification |
|---|---|---|
| `src/legacy/` | 4,120 | no references: vulture 100% confidence, `git grep` 0 hits (`d4e5f6a`) |
| `requests` (dependency) | 0 (dependency) | no references: deptry DEP002, `git grep` 0 hits (`b7c8d9e`) |
| Added by Tasks 1 and 4 | -212 | caching and an index structure (`f1e2d3c`, `0a9b8c7`) |
| **Total** | **9,184** | 18,204 → 9,020 (-50.4%) |

## 4. Property tests

| Bug (commit or issue ID) | Property tested | Test file | Verified fails on revert |
|---|---|---|---|
| `3f2a1bc` (#142) | merged intervals are disjoint, sorted, and cover the same points | `tests/property/test_bug_3f2a1bc_merge.py` | yes |
| `9e8d7c6` | parse then format round-trips every valid record | `tests/property/test_bug_9e8d7c6_roundtrip.py` | no — revert conflicts in `src/io.py` |

## 5. Invariants

| Invariant | Location | Status | Proof artifact or counterexample |
|---|---|---|---|
| INV-001 balance stays ≥ 0 after `withdraw` | `src/account.py:57` | COUNTEREXAMPLE | `withdraw(Account(5), 7)` leaves balance -2 |
| INV-002 lock A is always taken before lock B | `src/sync.go:88` | PROVED | `verification/INV-002.tla`, TLC with 3 workers, exit 0 |
| INV-003 batch IDs are unique | `src/batch.ts:19` | UNRESOLVED | no verifier installed; fast-check 10,000 cases, no counterexample |

## 6. Blockers

- **[real] Speed 27.7x of 100x** — 71% of the remaining time is SQLite `fsync` at `src/store.py:120`;
  no allowed lever removes durable writes without changing behavior.
- **[missing check: golden scenario for `export --csv`] Speed** — a streaming rewrite of `src/export.py`
  was not tried: no scenario covers its output. Next run: record that scenario first.
- **[assumed, tried] Lines 41% of 50%** — the unexported `formatLegacy` helper was kept "in case";
  removed in `c3d4e5f` (no references: `deadcode`, `git grep -w` 0 hits). The remaining 9% is
  exported API (`[real]`).
- **[real] 2 property tests unverified** — the reverts of `9e8d7c6` and `5a4b3c2` conflict with later code.
- **[missing check: verifier] 3 invariants UNRESOLVED** — no verifier installed; the user declined
  installing Dafny.
````

## Rules for filling it

- The six headings appear once each, in this order, with these numbers.
- Each Summary row matches its section: the Overall speed row, the Deletions total, the count of
  Property-test rows, and the status counts in Invariants.
- The Deletions total equals the before-to-after change in non-test lines from Step 6. The "Added by"
  row makes the rows reconcile with it.
- Every missed target, unverified test, untestable bug, UNRESOLVED invariant, unswept area and
  unprocessed candidate has a Blockers bullet with its number and concrete reason, opening with its
  tag from the *what would it take* pass: `[real]`, `[missing check: <check>]` or `[assumed, tried]`
  (`references/ambition.md`). Each `[real]` and `[missing check]` bullet also has an `IMPOSSIBLE.md`
  entry. If nothing was missed, the Blockers section says `None — every in-scope target was met.`
- The revert-rate line copies `optimize_metrics.py ledger` at the end of Step 6.
- Cite a RUN_DIR file only if it is a record (`references/preflight.md` → *Cleanup*); the sweep deletes
  the rest.
- A cell never holds an estimate. A value that was not measured says `not measured — <reason>`.
