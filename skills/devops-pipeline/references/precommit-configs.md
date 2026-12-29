# Pre-commit Configurations by Language

Philosophy: **run as much as possible locally, with the fastest free tools**. `pre-commit`-stage hooks catch issues immediately (budget: under 10 seconds on changed files); `pre-push`-stage hooks run the whole test suite while it fits, then only the tests the push affects, plus E2E tests, before code leaves the machine (budget: under 60 seconds). GitHub Actions keeps only the version matrix, CI-only scans, deploys, and a diff-scoped bypass guard.

**Stage names.** pre-commit 3.2 renamed `commit` to `pre-commit` and `push` to `pre-push`. The old names still work on 4.x but emit a deprecation warning and are scheduled for removal, so every config below uses the new names, and pins `pre-commit-hooks` v6.0.0, whose manifest uses them too. To upgrade an existing file in place:

```bash
pre-commit migrate-config
```

**Default stages.** A hook with no `stages:` runs in every stage, including `pre-push`, so without `default_stages: [pre-commit]` each push (and the CI guard's push-stage leg) re-runs the whole commit stage. Six `pre-commit-hooks` hooks (`trailing-whitespace`, `end-of-file-fixer`, `check-added-large-files`, and three more) declare their own stages in their manifest, which `default_stages` does not override. They take milliseconds on changed files; give them `stages: [pre-commit]` only if the repeat matters.

## Table of Contents

- [Tool selection by language](#tool-selection-by-language)
- [JavaScript/TypeScript](#javascripttypescript)
- [Python](#python)
- [Go](#go)
- [Rust](#rust)
- [Java](#java)
- [Multi-language](#multi-language)
- [Fast linters and type checkers](#fast-linters-and-type-checkers)
- [Fast checks belong in hooks, not in AGENTS.md](#fast-checks-belong-in-hooks-not-in-agentsmd)
- [Fast test runs](#fast-test-runs)
- [CLI End-to-End Testing](#cli-end-to-end-testing)
- [Common Options](#common-options)
- [Sources](#sources)

## Tool selection by language

| Language | Formatter | Linter | Type Check | Security | Tests |
|----------|-----------|--------|------------|----------|-------|
| JS/TS | Prettier | Oxlint (+ ESLint for rules it lacks) | tsc 7 (benchmark `bun check`, `tsrs`) | npm audit | Vitest |
| Python | Ruff/Black | Ruff | mypy (benchmark Pyrefly, ty) | Bandit | pytest + pytest-xdist (a dev dependency) |
| Go | gofmt | golangci-lint | built-in | gosec | go test |
| Rust | rustfmt | Clippy | built-in | cargo-audit | cargo test |
| Java | google-java-format | Checkstyle | - | SpotBugs | mvn test |

Lanes come from the SKILL's Check Routing Table; do not re-split them here.

## JavaScript/TypeScript

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
      - id: check-added-large-files

  - repo: local
    hooks:
      - id: prettier
        name: prettier
        entry: npx prettier --write --ignore-unknown
        language: system
        types: [text]
        files: \.(js|jsx|ts|tsx|json|css|scss|md)$

      # Oxlint first. Its default severity is "warning" with exit code 0, so the
      # hook fails only because .oxlintrc.json sets categories to "error".
      - id: oxlint
        name: oxlint
        entry: npx oxlint --fix
        language: system
        files: \.(js|jsx|ts|tsx|mjs|cjs)$

      # ESLint only for rules Oxlint lacks, with eslint-plugin-oxlint turning off
      # every rule Oxlint already runs. Add .eslintcache to .gitignore; leave the
      # cache flags out for type-aware, import or project-local rules (see
      # "Oxlint for JavaScript/TypeScript"):
      # - id: eslint
      #   name: eslint (rules Oxlint lacks)
      #   entry: npx eslint --fix --cache --cache-strategy content
      #   language: system
      #   files: \.(js|jsx|ts|tsx)$
      #   require_serial: true   # one process writes the cache file

      # TypeScript 7's native tsc; benchmark faster checkers before swapping
      # (see "Fast linters and type checkers").
      - id: typecheck
        name: typecheck
        entry: npx tsc --noEmit
        language: system
        pass_filenames: false

      # Only the tests that import the staged files (in the CI guard, the PR
      # diff's files); see "Related tests on commit".
      - id: test-unit
        name: unit tests (related to changed files)
        entry: npx vitest related --run --passWithNoTests --no-fsModuleCache
        language: system
        files: \.(js|jsx|ts|tsx|mjs|cjs|mts|cts)$
        require_serial: true

      # Full test suite on push while it fits the 60-second budget. Past that,
      # swap in the affected-tests hook below (see "Fast test runs").
      # always_run: a deletion-only push passes no file, and would skip it.
      - id: test-full
        name: full test suite
        entry: npm test
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]

      # - id: test-affected
      #   name: affected tests
      #   entry: bash scripts/affected-tests.sh
      #   language: system
      #   pass_filenames: false
      #   always_run: true
      #   stages: [pre-push]

      # The build on push: the matrix runs on the default branch only, so
      # nothing else builds a PR.
      - id: build
        name: build
        entry: npm run build
        language: system
        pass_filenames: false
        stages: [pre-push]

      # If this is a CLI tool, add E2E hook on push stage:
      # - id: e2e-cli
      #   name: CLI end-to-end tests
      #   entry: bash scripts/e2e_test.sh
      #   language: system
      #   pass_filenames: false
      #   stages: [pre-push]
```

> **Note on unit vs full tests**: the commit hook runs the tests that import the staged files, and `test` runs them all on push. If slow integration tests share the Vitest config, put them in their own Vitest project and add `--project unit` to the commit hook's entry.

> **Install every hook tool as a devDependency** (`prettier`, `oxlint`, `typescript`, `vitest`). `npx` then resolves the local copy instead of downloading the tool on every run, and the CI guard's npm cache covers it.

## Python

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-toml
      - id: check-added-large-files
      - id: debug-statements

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.17.3
    hooks:
      - id: ruff-check
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v2.4.1
    hooks:
      - id: mypy
        additional_dependencies: []  # Add type stubs as needed

  - repo: https://github.com/PyCQA/bandit
    rev: 1.9.4
    hooks:
      - id: bandit
        args: ["-c", "pyproject.toml"]
        additional_dependencies: ["bandit[toml]"]

  - repo: local
    hooks:
      # Unit tests related to the staged files by name (in the CI guard, the PR
      # diff's files); see "Related tests on commit" for scripts/related-tests.py.
      - id: pytest-unit
        name: pytest unit tests (related to changed files)
        entry: python3 scripts/related-tests.py --tests tests/unit
        language: system
        types: [python]
        require_serial: true

      # Full suite (unit + integration) on push. `-n auto` needs pytest-xdist
      # in the dev extras (see the note below): one worker per available CPU
      # (physical cores when psutil is installed). always_run: a deletion-only
      # push passes no file, and would skip it.
      - id: pytest-full
        name: pytest full suite
        entry: pytest -n auto --tb=short -q
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]

      # CLI E2E tests on push (if this is a CLI tool)
      # - id: e2e-cli
      #   name: CLI end-to-end tests
      #   entry: bash scripts/e2e_test.sh
      #   language: system
      #   pass_filenames: false
      #   stages: [pre-push]
```

> **Install every hook tool as a dev dependency** (`pytest`, `pytest-xdist`, plus `pytest-cov` for CI coverage), in the project's dev extras (`[project.optional-dependencies] dev`, or `[dependency-groups] dev` with uv). `pytest -n auto` comes from pytest-xdist: when the dev extras lack it, add `pytest-xdist` to them, shown in the diff, or pytest stops with `unrecognized arguments: -n`. The CI guard and matrix install the same extras (`pip install -e ".[dev]"`; for a uv `[dependency-groups] dev`, `uv sync --locked` as in the [With uv](github-actions.md#with-uv) snippet), so the hook runs there too. With Poetry, put them in `[dependency-groups] dev` or `[tool.poetry.group.dev.dependencies]`: plain `poetry install` skips a `[project.optional-dependencies] dev` extra unless it gets `--extras dev`.

> **Upgrading an older config.** `ruff-pre-commit` renamed the `ruff` hook to `ruff-check`; `ruff` still works as a legacy alias. `ruff-format` now also formats Python code blocks in Markdown files, so the first run can rewrite a README. mypy 2 turns on `--local-partial-types` and `--strict-bytes` by default, so the jump from mirrors-mypy v1 can report new errors: fix them, or turn the flags off in the mypy config while you migrate.

### Alternative: Black instead of Ruff formatter

```yaml
  - repo: https://github.com/psf/black
    rev: 26.10.1
    hooks:
      - id: black

  - repo: https://github.com/pycqa/isort
    rev: 9.0.2
    hooks:
      - id: isort
```

## Go

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml

  - repo: local
    hooks:
      - id: go-fmt
        name: go fmt
        entry: gofmt -w
        language: system
        types: [go]

      - id: go-vet
        name: go vet
        entry: go vet ./...
        language: system
        pass_filenames: false

      - id: golangci-lint
        name: golangci-lint
        entry: golangci-lint run --fix
        language: system
        types: [go]
        pass_filenames: false

      - id: gosec
        name: gosec
        entry: gosec ./...
        language: system
        pass_filenames: false

      # Short tests of the packages the staged files belong to (in the CI guard,
      # the PR diff's packages); see "Related tests on commit".
      - id: go-test-unit
        name: go unit tests (changed packages)
        entry: bash -c 'dirs=(); for f in "$@"; do dirs+=("./$(dirname "$f")"); done; pkgs=$(go list -e -f "{{if or .GoFiles .TestGoFiles .XTestGoFiles}}{{.ImportPath}}{{end}}" "${dirs[@]}") || exit; [ -z "$pkgs" ] || xargs go test -short <<< "$pkgs"' --
        language: system
        types: [go]
        exclude: (^|/)(testdata|vendor)/
        require_serial: true

      # Full tests (including integration) on push, deletion-only pushes too
      - id: go-test-full
        name: go full test suite
        entry: go test -race ./...
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]

      # CLI E2E on push (if this is a CLI tool)
      # - id: e2e-cli
      #   name: CLI end-to-end tests
      #   entry: bash scripts/e2e_test.sh
      #   language: system
      #   pass_filenames: false
      #   stages: [pre-push]
```

## Rust

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-toml

  - repo: local
    hooks:
      - id: cargo-fmt
        name: cargo fmt
        entry: cargo fmt --
        language: system
        types: [rust]

      - id: cargo-clippy
        name: cargo clippy
        entry: cargo clippy --all-targets --all-features -- -D warnings
        language: system
        types: [rust]
        pass_filenames: false

      # Without git's repository variables: see "cargo audit and the index" below.
      - id: cargo-audit
        name: cargo audit
        entry: bash -c 'unset $(git rev-parse --local-env-vars); exec cargo audit'
        language: system
        pass_filenames: false

      # Unit tests on every commit: the whole crate (see "Related tests on commit")
      - id: cargo-test-unit
        name: cargo unit tests
        entry: cargo test --lib
        language: system
        types: [rust]
        pass_filenames: false

      # All tests (unit + integration + doc tests) on push, deletion-only pushes too
      - id: cargo-test-full
        name: cargo full test suite
        entry: cargo test --all-features
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]

      # CLI E2E on push (if this is a CLI tool)
      # - id: e2e-cli
      #   name: CLI end-to-end tests
      #   entry: bash scripts/e2e_test.sh
      #   language: system
      #   pass_filenames: false
      #   stages: [pre-push]
```

**`cargo audit` and the index.** `git commit` gives its hooks `GIT_INDEX_FILE`, the path of the repository's index. `cargo audit` updates the RustSec advisory database (`~/.cargo/advisory-db`) with git, and with that variable set its checkout writes the advisory database's index to that path. The repository's index then lists the advisory database's files, whose blobs it does not have, and `git status` and `git reset` stop with `fatal: unable to read <sha>`. The dry run cannot show this: `pre-commit run` outside a commit sets no `GIT_INDEX_FILE`. So the hook's entry unsets every repository variable first (`git rev-parse --local-env-vars` lists them); give the same prefix to any other hook that runs git in another repository. An index already overwritten is rebuilt from the last commit with `git read-tree HEAD`, which leaves the working tree and its uncommitted changes alone; staged changes must be staged again.

Checked with cargo-audit 0.23.0, git 2.56.1 and pre-commit 4.7.0: `GIT_INDEX_FILE=<path> cargo audit` wrote a 164 KB index to `<path>`; a `git commit` that ran the plain `cargo audit` hook left the index with the advisory database's 1,587 entries, and a commit of `Cargo.lock` through the entry above left the repository's own 124.

## Java

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-xml

  - repo: https://github.com/macisamuele/language-formatters-pre-commit-hooks
    rev: v2.12.0
    hooks:
      - id: pretty-format-java
        args: [--autofix]

  - repo: local
    hooks:
      - id: checkstyle
        name: checkstyle
        entry: mvn checkstyle:check -q
        language: system
        pass_filenames: false

      - id: spotbugs
        name: spotbugs
        entry: mvn spotbugs:check -q
        language: system
        pass_filenames: false

      # Unit tests on commit: the whole module (see "Related tests on commit")
      - id: test-unit
        name: unit tests
        entry: mvn test -pl . -Dtest="**/unit/**" -q
        language: system
        types: [java]
        pass_filenames: false

      # Full tests on push, deletion-only pushes too
      - id: test-full
        name: full test suite
        entry: mvn test -q
        language: system
        pass_filenames: false
        always_run: true
        stages: [pre-push]
```

## Multi-language

For monorepos or projects with multiple languages. pre-commit always execs from the **repo root**; `files:` only filters which files trigger the hook, it does not change cwd. Copy remote hooks from the language sections above and scope them with `files:`. Rewrite local `language: system` entries so they target the package dir — a bare `npm test` will not see `frontend/package.json` or `frontend/node_modules`.

```yaml
# Hooks with no `stages:` run in EVERY stage; this keeps them on commit only.
# Hooks whose own manifest sets `stages:` (e.g. trailing-whitespace, end-of-file-fixer,
# check-added-large-files, isort) keep theirs and also run on push.
default_stages: [pre-commit]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
      - id: check-toml
      - id: check-added-large-files
      - id: detect-private-key

  - repo: local
    hooks:
      # `npx --prefix` resolves frontend/node_modules; it does not change cwd,
      # so name the Oxlint config explicitly.
      - id: oxlint
        name: oxlint
        entry: npx --prefix frontend oxlint -c frontend/.oxlintrc.json --fix
        language: system
        files: ^frontend/.*\.(js|jsx|ts|tsx)$

      - id: typecheck
        name: typecheck
        entry: npx --prefix frontend tsc --noEmit -p frontend
        language: system
        files: ^frontend/
        pass_filenames: false

      # Vitest resolves `related` paths against its root, so strip `frontend/`.
      - id: test-unit
        name: frontend unit tests (related to changed files)
        entry: bash -c 'cd frontend && npx vitest related --run --passWithNoTests --no-fsModuleCache "${@#frontend/}"' --
        language: system
        files: ^frontend/.*\.(js|jsx|ts|tsx|mjs|cjs|mts|cts)$
        require_serial: true

      # No always_run on the push suites here: it would override `files:`, so a
      # backend-only push would run the frontend suite too. The path-filtered
      # default-branch matrices catch what a deletion-only change breaks.
      - id: test-full
        name: frontend full test suite
        entry: npm --prefix frontend test
        language: system
        files: ^frontend/
        pass_filenames: false
        stages: [pre-push]

      - id: pytest-unit
        name: pytest unit tests (related to changed files)
        entry: python3 scripts/related-tests.py --tests backend/tests/unit
        language: system
        files: ^backend/
        types: [python]
        require_serial: true

      - id: pytest-full
        name: pytest full suite
        entry: pytest backend/tests --tb=short -q
        language: system
        files: ^backend/
        pass_filenames: false
        stages: [pre-push]
```

---

## Fast linters and type checkers

Pick the fastest free tool the stack supports, benchmark it on the repository, and keep the established tool as the arbiter until the fast one reports the same findings. Vendor numbers are claims to verify, not guarantees.

### Oxlint for JavaScript/TypeScript

Oxlint (oxc project, 1.x, MIT) implements ESLint core plus the typescript-eslint, React, Jest, Vitest, import, unicorn, and jsx-a11y rule families natively in Rust; the project reports 50–100× ESLint's speed. Type-aware rules run through TypeScript 7's native checker (`--type-aware`), and JS plugins for existing ESLint plugins are alpha.

- **Replace ESLint** when Oxlint covers the rules the repository uses. `npx @oxlint/migrate` converts an existing ESLint configuration.
- **Keep ESLint only for rules Oxlint lacks**: run Oxlint first and add `eslint-plugin-oxlint`, which turns off every ESLint rule Oxlint already runs.
- **Cache ESLint on developer machines only.** `--cache` skips files whose content and configuration did not change, and still reports their errors on every run. Leave `.eslintcache` in the repository root, git-ignored: a fresh CI checkout then has none, so every file in the diff is checked at least once per job. Never restore it with `actions/cache`, and never place it under `node_modules/`, which a CI cache may keep. A cached result looks only at the file itself, so a rule that reads other files can pass out of date: with ESLint 10.17.0, `no-floating-promises` stayed green after the imported function became async, and failed without the cache. ESLint also misses a code change in a local rule or plugin that has no `meta` name and version, and a custom parser without `meta` fails with the cache on. Leave the two cache flags out when type-aware, import or project-local rules run in this hook, and run `npx eslint .` without them when a result looks wrong.
- **Make it fail.** Oxlint reports findings as warnings and exits 0 by default (checked with oxlint 1.90.0: `debugger` and `x == NaN` both passed), so set the categories to `error` or pass `--deny-warnings`.
- **Agents don't mind strict rules.** On a new repository, turn on `suspicious` too. On an existing one, propose stricter categories in the diff with the count of new findings; never enable them silently, and never relax a rule to get green.

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["typescript", "unicorn", "oxc", "import", "vitest"],
  "categories": {
    "correctness": "error",
    "suspicious": "error",
    "perf": "warn"
  }
}
```

Save it as `.oxlintrc.json`. Setting `plugins` replaces the default plugin set, so list every plugin the repository needs (`react`, `jsx-a11y`, `jest`, and so on). A `warn` category is advisory: it prints findings but never fails the hook, so only the `error` categories gate a commit.

### TypeScript checkers

| Checker | Status (2026-11-01) | Use |
|---|---|---|
| `tsc` from TypeScript 7 | Stable since 7.0 (July 2026): the native Go compiler in the regular `typescript` package; Microsoft reports 8–12× faster full builds than 6.0 | Default, and the arbiter |
| `bun check` | Bun 1.4.3 and later: reads `tsconfig.json`, reports TypeScript 7's errors, uses every core, and pins one exact TypeScript version | Candidate when the repository already uses Bun |
| `tsrs` (oxc-project) | Pre-1.0 Rust port of the TypeScript 7 checker, tracking 7.1; aims at full conformance | Local experiments only until it reaches 1.0 |

```bash
# Benchmark on this repository, warm, three runs each; keep the fastest one that
# reports the same errors as tsc.
time npx tsc --noEmit
time bun check
time npx tsrs --noEmit --fast
```

- TypeScript 7.0 ships no programmatic API. Tools that embed TypeScript (typescript-eslint's type-aware rules, Volar for Vue, Astro, and Svelte, Angular templates) need 6.0 next to it: `@typescript/typescript6` provides `tsc6`.
- `tsc --checkers` (default 4) sets the number of checker workers; on a 2-vCPU runner, benchmark `--checkers 2`. The flag is experimental.
- `bun check` runs a `check` script from `package.json` instead of the checker when one exists, so name the script `typecheck`.

### Python

Ruff already covers lint and format. For types, mypy stays the arbiter; benchmark Pyrefly (Meta, 1.x) and ty (Astral, beta, 0.0.x versions) on the repository, and adopt one locally only when it reports the same errors.

## Fast checks belong in hooks, not in AGENTS.md

A line in AGENTS.md such as "run lint and typecheck before pushing" is advice. An agent deep in a long task skips steps, and nothing notices. A git hook runs on every commit or push, blocks it on failure, and prints the error the agent then fixes; the CI bypass guard catches the `--no-verify` cases. So:

- Put the fast checks in hooks. If the repository has an AGENTS.md (or CLAUDE.md), propose one line saying the hooks exist and must not be bypassed, instead of a list of commands; don't create the file just for that line.
- Keep the budgets: commit stage under 10 seconds on changed files, push stage under 60 seconds. When a commit-stage check outgrows its budget, such as a type-check over 10 seconds, move it to `pre-push` rather than dropping it. On `pre-push`, file-based hooks receive only the files changed in the pushed range, so they stay fast.

## Fast test runs

**No retries.** Nothing here reruns a failing test: no `--reruns` or `pytest-rerunfailures`, `jest.retryTimes`, Vitest `retry`, Playwright `retries` above 0, or a loop that runs a hook again. A flaky test is root-caused, or deleted with a written reason once the user approves that finding ([Find test retries](github-actions.md#3-find-test-retries)).

### Related tests on commit

The commit-stage unit hook keeps `pass_filenames` on, so it gets the staged files, and runs only the tests related to them. In the CI guard's `--from-ref`/`--to-ref` run the same hook gets the files changed in the pull request, so its repeat of the unit tests shrinks to the diff, and no hook id goes into `SKIP`. The push stage still runs the whole suite (or `scripts/affected-tests.sh` past the 60-second budget), locally and in the guard: it is the gate, and the commit hook is fast feedback. So the commit hook exits 0 when nothing is related, while `affected-tests.sh` fails closed, because the default-branch run is the only thing behind it.

- **Deletion-only changes.** pre-commit passes no deleted file to a hook, so when a change deletes the only files in a hook's scope, every hook without `always_run` reports `(no files to check)` and is skipped, the commit hook included. The push-stage suite of the JS/TS, Python, Go, Rust, and Java templates has `always_run: true`, so it still runs, on `git push` and in the guard's push stage (the Minimal workflow's too), and fails on what the deletion broke. `scripts/affected-tests.sh` runs the whole suite when the diff deletes code, so removing dead code passes. `always_run` also runs the suite over an empty range; a docs-only push already ran it, since it has no `files:` filter. Multi-language leaves `always_run` off: it overrides `files: ^frontend/`, so a backend-only push would also run the frontend suite (twice the push time, and more billed guard minutes on a private repository), and the guard skips `npm ci` for it. There, a deletion-only change is caught after merge by that language's path-filtered default-branch matrix. Type-check and build hooks still skip a deletion-only change: a deleted module that only an `import type` uses passes until the next change.
- **`require_serial: true` on every related-test hook.** Without it, pre-commit splits the file list into parallel runs: on a 2-CPU machine a five-file diff started two Vitest runs, and one test file ran in both.
- **Budget.** A commit to a module that most tests import selects most of the suite. When the related run passes 10 seconds, move the hook to `pre-push`, as for any commit-stage check.

| Language | Hook | Selects | Misses (caught by the push-stage suite, which runs on deletion-only changes too, or, past the push budget, by `affected-tests.sh`'s full run on deletions and the default-branch full run; in Multi-language a deletion-only change waits for that language's default-branch matrix) |
|---|---|---|---|
| JS/TS | `vitest related --run --passWithNoTests --no-fsModuleCache` | Tests whose static imports reach a staged file | Dynamic `import()`, files read at run time, changes the `files:` filter drops, deleted modules |
| Python | `scripts/related-tests.py` (below) | Changed test files; `test_<module>.py` and `<module>_test.py` for a changed module; the whole test directory for a `conftest.py` | Tests that reach a module through another one or are named differently, deleted modules, data files |
| Go | `go test -short` on the changed files' directories that hold a package for this build | The changed packages' own tests (Go drops duplicate package arguments) | Packages that import a changed package; deleted files; directories with no package for this build (all files behind a build tag) are skipped, not failed. A nested module is skipped here and `go test ./...` never enters it either, so give it its own hook or CI step |
| Rust, Java | Whole suite | — | Nothing but deletion-only changes. Cargo builds and tests the whole crate; Maven compiles the whole module first; mapping files to `-p` crates or `-Dtest` classes is not simple enough to be correct, so these stay whole until they pass 10 seconds. They run only when a Rust or Java file changed. |

- **Vitest.** The `files:` filter passes only JS/TS files: `README.md` alone selects nothing, and `package.json` is one of Vitest's `forceRerunTriggers`, which would run the whole suite on commit. A `vitest.config.*` change still runs everything, which is right for a config change. Vitest 5.0.5 already defaults `related` to `passWithNoTests`; the flag keeps that explicit.
- **Module cache.** Vitest 5 caches transformed modules on disk by default (`fsModuleCache`, in `node_modules/.vitest-cache`). After a run while an imported module was missing (a checkout of a branch that deletes it, then a switch back), the cached graph no longer links that module to its tests: `related` selects nothing and the hook passes a commit whose tests fail. `--no-fsModuleCache` makes the hook build the graph fresh.
- **Paths.** Vitest resolves `related` paths against its root. In a subdirectory package, `--root frontend frontend/src/x.ts` selects no test and exits 0; the Multi-language template runs `cd frontend` and strips the prefix instead.
- **`--tests`.** Set it to the repo's real unit-test directory (`tests/unit` is only the default). The script fails when that directory is missing, so a flat `tests/` layout can't silently select nothing.
- **Why not pytest-testmon.** It selects tests from a coverage database (`.testmondata`) that only a prior full `--testmon` run creates. The guard starts without one, so the CI repeat would stay the whole suite. It also ignores the file list pre-commit passes. Locally it is a free option; add `.testmondata` to `.gitignore`.

```python
"""scripts/related-tests.py: run the unit tests related to the files pre-commit passes.

pre-commit passes the staged files on commit, and the PR diff's files in the CI
guard's --from-ref/--to-ref run. A changed test file runs itself; a changed module
foo.py (or pkg/__init__.py) runs test_foo.py and foo_test.py (test_pkg.py) under the
test directory; a changed conftest.py runs the whole directory. Nothing related
exits 0, because the push-stage full suite is the gate.
"""

import subprocess
import sys
from pathlib import Path

args = sys.argv[1:]
tests = Path("tests/unit")
if args[:1] == ["--tests"]:
    tests, args = Path(args[1]), args[2:]
if not tests.is_dir():
    sys.exit(
        f"related-tests: {tests} not found; pass --tests <the unit test directory>"
    )

selected = set()
for f in map(Path, args):
    is_test = f.name.startswith("test_") or f.stem.endswith("_test")
    if f.name == "conftest.py":
        selected.add(str(tests))
    elif is_test and tests in f.parents:
        selected.add(str(f))
    else:
        stem = f.parent.name if f.stem == "__init__" else f.stem
        for pattern in (f"test_{stem}.py", f"{stem}_test.py"):
            selected.update(str(t) for t in tests.rglob(pattern))

if not selected:
    print("related-tests: no unit test matches these files; pre-push runs them all.")
    sys.exit(0)
code = subprocess.call([sys.executable, "-m", "pytest", "-x", "-q", *sorted(selected)])
sys.exit(0 if code == 5 else code)  # 5: the selected files collected no test
```

Checked with pre-commit 4.7.0, Vitest 5.0.5, pytest 9.2.0, and Go 1.27.3. In each case the guard's commit stage ran only the related tests, the push stage ran the full suite, and a diff that touched only an untested module passed with zero tests. A Python change that broke only an integration test passed the commit stage and failed the push stage.

### Affected tests on push and in the CI guard (Vitest)

Use it when the whole suite no longer fits the 60-second push budget. pre-commit exports `PRE_COMMIT_FROM_REF` and `PRE_COMMIT_TO_REF` to hooks on `pre-push`, and in the CI guard's `--from-ref`/`--to-ref` run. This script runs only the tests that range affects, runs everything when there is no range or the range deletes code, and fails closed. Its hook keeps `always_run: true`, as in the JS/TS template:

```bash
#!/usr/bin/env bash
# scripts/affected-tests.sh: run the tests a push or PR affects, and fail closed.
# `vitest run --changed` exits 0 when it selects nothing, so a broken selection
# would otherwise report green with zero tests. --no-fsModuleCache: a stale
# on-disk module cache selects too few tests.
set -euo pipefail
# Paths that may change without selecting a test. Everything else is code.
skip_re='^(docs/|\.github/)|\.md$'
base="${PRE_COMMIT_FROM_REF:-}"
to="$(git rev-parse "${PRE_COMMIT_TO_REF:-HEAD}")"
# No range (a push that includes the root commit, the default-branch --all-files run),
# or a push of a branch other than the checked-out one: run everything.
if [ -z "$base" ] || [ "$to" != "$(git rev-parse HEAD)" ]; then
  exec npx vitest run --no-fsModuleCache
fi
# A deleted (or renamed) code file selects no test, and what it breaks may
# import it from anywhere: run everything.
deleted="$(git diff --name-only --no-renames --diff-filter=D "$base" "$to" | grep -Ev "$skip_re" || true)"
if [ -n "$deleted" ]; then
  exec npx vitest run --no-fsModuleCache
fi
code_changed="$(git diff --name-only --diff-filter=d "$base" "$to" | grep -Ev "$skip_re" || true)"
selected="$(npx vitest list --changed "$base" --filesOnly --no-fsModuleCache | wc -l)"
if [ -n "$code_changed" ] && [ "$selected" -eq 0 ]; then
  echo "affected-tests: these changed files selected no test:" >&2
  echo "$code_changed" >&2
  echo "Add a test that imports them, add them to forceRerunTriggers, or extend skip_re." >&2
  exit 1
fi
exec npx vitest run --changed "$base" --passWithNoTests --no-fsModuleCache
```

`skip_re` lists what may be skipped, never what must run: a new directory or config file counts as code until someone adds it. Verified with Vitest 5.0.5: a change to an untested module selects no test and `vitest run --changed` exits 0 (the script exits 1 instead), and a tsconfig-only change selects no test unless tsconfig files are in `forceRerunTriggers`. The script catches an empty selection, not a partial one (untracked local test files also count as changed for Vitest); the default-branch full run catches the rest. Checked again with pre-commit 4.7.0 and Vitest 5.0.5 under a stale module cache (a suite run while `src/math.ts` was missing): with the cache on, `vitest list --changed` selected 2 of the 3 affected test files and a broken `math.ts` passed; with `--no-fsModuleCache` it selected all 3 and the push failed. Deleting an imported module fails the push, and deleting dead code runs the whole suite and passes. Monorepos use `nx affected` or `turbo run test --affected` the same way; see [github-actions.md](github-actions.md#affected-only-on-pull-requests-full-suite-on-the-default-branch).

### Vitest: `isolate: false`

By default Vitest runs every test file in a fresh worker, child process, or VM context, re-importing the module graph each time. `isolate: false` (CLI `--no-isolate`) reuses workers: imported modules stay cached, so the app is imported once per worker instead of once per file. Measure on the repository before claiming a speedup.

Adopt it when a benchmark on the repository shows it faster and the suite passes with the reset hook below; otherwise keep isolation. The cost is shared state. Module-level singletons, spies, environment and global stubs, fake timers, and the DOM leak from one file into the next. (Checked with Vitest 5.0.5: two files that each push to a module-level store pass with isolation and fail without it, and pass again with the reset hook.) Setup files run before every test file even with isolation off, so a top-level `afterAll` in a setup file is a per-file reset hook:

```ts
// test/reset-state.ts — in test.setupFiles; runs before EVERY test file.
// Contract: a test leaves no module state, timer, env or global stub, mock,
// server, or DOM node behind. The config restores mocks and stubs; this file
// resets each module-level singleton the app keeps.
import { afterAll, vi } from "vitest";
import { resetStore } from "../src/store";

afterAll(() => {
  resetStore();
  vi.useRealTimers();
});
```

```ts
// vitest.config.ts
import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    isolate: false, // import the app once per worker
    setupFiles: ["test/reset-state.ts"], // per-file reset hook
    restoreMocks: true, // vi.restoreAllMocks() before each test
    unstubEnvs: true,
    unstubGlobals: true,
    forceRerunTriggers: [
      ...configDefaults.forceRerunTriggers,
      "**/tsconfig*.json",
      "**/package-lock.json",
      "**/pnpm-lock.yaml",
      "test/reset-state.ts",
    ],
  },
});
```

- Write the cleanup contract down: the comment at the top of the reset file, linked from the repository's testing docs.
- `isolate` has no effect on the `vmThreads` and `vmForks` pools; use `threads` or `forks`.
- `restoreMocks` can break async concurrent tests: one finishing test restores the spies others still use.
- Files that genuinely need a fresh environment go into a separate Vitest project with `isolate: true` (for example `**/*.isolated.test.ts`).
- A test that fails only with `isolate: false` has found a leak. Fix the leak or move the file to the isolated project; never delete or skip the test to get green.
- Workers: `maxWorkers` defaults to all available parallelism in run mode (4 on a public GitHub runner, 2 on a private one, more on a laptop). Benchmark `--maxWorkers=50%` before hard-coding anything.

### pytest

pytest already runs every file in one process, so there is no per-file re-import to remove. The equivalent speedup is parallel workers:

- `pytest -n auto` (pytest-xdist, a dev dependency) starts one worker per available CPU (physical cores when psutil is installed); `-n logical` one per logical core (needs `psutil`).
- `--dist loadfile` keeps each file's tests on one worker (module fixtures built once); `--dist worksteal` rebalances uneven files.
- Avoid per-test process isolation (`pytest-forked`'s `--forked`) unless a test needs it; mark those tests and run them separately.

The leak risk is the same, since tests share a process. The per-file reset is an autouse fixture scoped to the module:

```python
# conftest.py: runs after every test module, like Vitest's per-file reset hook.
import pytest

from myapp import cache, settings


@pytest.fixture(autouse=True, scope="module")
def reset_global_state():
    yield
    cache.clear()
    settings.reset()
```

Prefer `monkeypatch` for environment variables and attributes inside a test; it undoes itself after each test.

---

## CLI End-to-End Testing

When the project is a CLI tool, create `scripts/e2e_test.sh` to smoke-test every command before pushing. This catches regressions that unit tests miss (argument parsing bugs, output format changes, exit code issues).

### Discovering all CLI commands

```bash
# Python (click / typer / argparse):
python -m myapp --help
python -m myapp <subcommand> --help

# Go (cobra / urfave/cli):
./bin/myapp --help
./bin/myapp <subcommand> --help

# Node.js (commander / yargs / meow):
node cli.js --help
node cli.js <subcommand> --help

# Rust (clap):
./target/debug/myapp --help
./target/debug/myapp <subcommand> --help
```

### E2E test script template (Bash)

```bash
#!/usr/bin/env bash
# scripts/e2e_test.sh — CLI end-to-end smoke tests
# Runs every command/subcommand with representative inputs.
# Exit code 0 = all passed. Non-zero = something broke.
set -euo pipefail

# Colors for output
RED='\033[0;31m'; GREEN='\033[0;32m'; NC='\033[0m'
PASSED=0; FAILED=0

check() {
  local desc="$1"; shift
  if "$@" > /dev/null 2>&1; then
    echo -e "  ${GREEN}✓${NC} $desc"
    ((PASSED++))
  else
    echo -e "  ${RED}✗${NC} $desc (cmd: $*)"
    ((FAILED++))
  fi
}

check_output() {
  local desc="$1"; local pattern="$2"; shift 2
  local out; out=$("$@" 2>&1)
  if echo "$out" | grep -q "$pattern"; then
    echo -e "  ${GREEN}✓${NC} $desc"
    ((PASSED++))
  else
    echo -e "  ${RED}✗${NC} $desc — expected '$pattern' in output"
    ((FAILED++))
  fi
}

echo "=== CLI E2E Tests ==="

# --- Version / help ---
check "--version flag"       myapp --version
check "--help flag"          myapp --help
check_output "--help output" "Usage" myapp --help

# --- Subcommand: list ---
check "list --help"          myapp list --help
check "list (no args)"       myapp list
check "list --format json"   myapp list --format json

# --- Subcommand: create ---
check "create --help"        myapp create --help
check "create with input"    myapp create --name "e2e-test" --dry-run

# --- Error handling ---
check_output "unknown command exits non-zero" "error\|Error\|unknown" \
  bash -c 'myapp totally-invalid-cmd 2>&1; true'

# --- Cleanup (if any temp artifacts were created) ---
# rm -rf /tmp/e2e-test-*

echo ""
echo "=== Results: ${PASSED} passed, ${FAILED} failed ==="
[ "$FAILED" -eq 0 ] || exit 1
```

### E2E test script template (Python)

For Python projects where `bash` scripting is awkward, use pytest with subprocess:

```python
# tests/e2e/test_cli.py
import subprocess, sys, pytest

CLI = [sys.executable, "-m", "myapp"]

def run(*args, **kwargs):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, **kwargs)

def test_version():
    r = run("--version")
    assert r.returncode == 0
    assert r.stdout.strip()

def test_help():
    r = run("--help")
    assert r.returncode == 0
    assert "Usage" in r.stdout

def test_subcommand_list():
    r = run("list", "--help")
    assert r.returncode == 0

def test_subcommand_list_runs():
    r = run("list")
    assert r.returncode == 0

def test_subcommand_create_dry_run():
    r = run("create", "--name", "e2e-test", "--dry-run")
    assert r.returncode == 0

def test_unknown_command_exits_nonzero():
    r = run("totally-invalid-command")
    assert r.returncode != 0
```

Wire this into pre-commit on the `pre-push` stage:
```yaml
- id: e2e-cli
  name: CLI end-to-end tests
  entry: pytest tests/e2e/ -v
  language: system
  pass_filenames: false
  stages: [pre-push]
```

---

## Common Options

### Run only on specific files

```yaml
hooks:
  - id: eslint
    files: ^frontend/  # Only frontend directory
```

### Skip specific files

```yaml
hooks:
  - id: prettier
    exclude: ^vendor/|\.min\.js$
```

### Run only on specific stages

Valid stage names on pre-commit 3.2+ are the git hook names themselves — `pre-commit`, `pre-push`, `pre-merge-commit`, `commit-msg`, `post-checkout`, `manual`, and the rest. A hook with no `stages:` key runs in every stage unless the top-level `default_stages` narrows it, which is why every template here sets `default_stages: [pre-commit]`.

```yaml
hooks:
  - id: pytest-full
    stages: [pre-push]  # only on git push, not on every commit
```

### Install push-stage hooks

`pre-commit install` wires up the `pre-commit` git hook only. Push-stage hooks need a second call, and forgetting it is the most common reason a carefully staged test suite never runs:

```bash
pre-commit install                         # installs the pre-commit git hook
pre-commit install --hook-type pre-push    # installs the pre-push git hook
```

### Run push-stage hooks manually

`pre-commit run` covers commit-stage hooks only. To exercise the push stage — locally or in the CI bypass guard — name it explicitly:

```bash
pre-commit run --all-files --hook-stage pre-push
```

### Bypass

`git commit --no-verify` and `git push --no-verify` skip every hook, and no configuration can prevent it. Treat local hooks as fast feedback, and keep the diff-scoped CI guard in [github-actions.md](github-actions.md) as the enforcement point.

---

## Sources

Fetched 2026-11-01; tool versions move fast, so re-check before changing a template.

- Oxlint usage and rule coverage: https://oxc.rs/docs/guide/usage/linter.html
- Oxlint configuration (`.oxlintrc.json`, categories, plugins): https://oxc.rs/docs/guide/usage/linter/config.html
- ESLint `--cache`, `--cache-location`, `--cache-strategy` (read 2026-12-29): https://eslint.org/docs/latest/use/command-line-interface#caching
- Oxlint releases (oxlint 1.90.0, 2026-10-27): https://github.com/oxc-project/oxc/releases
- Announcing TypeScript 7.0 (2026-07-08: native compiler in `typescript`, 8–12× full builds, no API in 7.0, `@typescript/typescript6`, `--checkers`): https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/
- `bun check` (Bun 1.4.3, 2026-10-10): https://bun.com/docs/runtime/check
- `tsrs` README (oxc-project, 0.20.x, pre-1.0, tracking TypeScript 7.1): https://github.com/oxc-project/tsrs
- Vitest `isolate`: https://vitest.dev/config/isolate
- Vitest `setupFiles` (run before each test file; with isolation off, modules are cached and the setup file re-runs): https://vitest.dev/config/setupfiles
- Vitest `maxWorkers` (all available parallelism in run mode): https://vitest.dev/config/maxworkers
- Vitest `forceRerunTriggers` (defaults; full run with `--changed`): https://vitest.dev/config/forcereruntriggers
- Vitest `restoreMocks` (async concurrent caveat): https://vitest.dev/config/restoremocks
- Vitest improving performance (pools, isolation, sharding): https://vitest.dev/guide/improving-performance
- Vitest CLI (`vitest related`: static imports only, paths relative to the root, `--run`; `--passWithNoTests`; `--no-fsModuleCache`): https://vitest.dev/guide/cli
- pytest-testmon (`.testmondata`, needs a full `--testmon` run before it can select): https://testmon.org/
- pytest-xdist distribution modes and `-n auto`/`-n logical`: https://pytest-xdist.readthedocs.io/en/stable/distribution.html
- ty (Astral, beta): https://github.com/astral-sh/ty
- Pyrefly (Meta, 1.4.0): https://github.com/facebook/pyrefly
- pre-commit (`PRE_COMMIT_FROM_REF`/`PRE_COMMIT_TO_REF`, `pass_filenames`, `require_serial`, `always_run`: "this hook will run even if there are no matching files", `--from-ref`/`--to-ref` files): https://pre-commit.com/
- Python template hook revs, each the latest release or tag, read 2026-11-01 from each repository's latest release page (tags sorted by version where a repo publishes no releases), hook ids checked in each rev's `.pre-commit-hooks.yaml`: `astral-sh/ruff-pre-commit` v0.17.3 (`ruff-check`, `ruff-format`, and `ruff` as a legacy alias), `pre-commit/mirrors-mypy` v2.4.1 (`mypy`), `PyCQA/bandit` 1.9.4 (`bandit`), `psf/black` 26.10.1 (`black`), `pycqa/isort` 9.0.2 (`isort`); `pre-commit/pre-commit-hooks` v6.0.0 is still the latest
- mypy 2.0 release notes (`--local-partial-types` and `--strict-bytes` on by default), fetched 2026-11-01: https://github.com/python/mypy/blob/master/CHANGELOG.md
