# AGENTS.md — Agent Skills Catalog

## Project
Skill **definitions** live in `skills/<name>/` (suite children in `skills/<umbrella>/<child>/`), helper scripts included. There is no plugin packaging: users install with `asm`, `npx skills`, `install.sh` or `remote-install.sh`. Installed copies under `~/.claude/skills/` and `~/.agents/skills/` are the runtime, not the source: edit only this repo.

## Commands
- Validate one skill: `python3 ~/.claude/skills/skill-creator/scripts/quick_validate.py skills/<name>`
- Score one skill: `asm eval skills/<name>` (`--json` for per-category scores)
- Package: `python3 ~/.claude/skills/skill-creator/scripts/package_skill.py skills/<name>` (writes `dist/`)
- Scaffold: `python3 ~/.claude/skills/skill-creator/scripts/init_skill.py <name> --path skills/`
- Check every `meta/<name>/evals/evals.json`: `python3 scripts/validate-evals.py`
- Run every documented clean-up block (`# clean-up: <glob>`) on a fixture (pre-push hook): `bash scripts/validate-cleanup.sh`
- Install the git hooks once per clone: `pre-commit install && pre-commit install --hook-type pre-push`
- Test one skill: `cd meta/<name> && python3 -m unittest discover -s tests -p 'test_*.py'` (stdlib `unittest`, not pytest)
- Test the skills a branch touches: `PRE_COMMIT_FROM_REF=origin/main PRE_COMMIT_TO_REF=HEAD bash scripts/affected-tests.sh` (without the refs it runs all 19 suites, about 4 minutes)
- Lint changed files: `pre-commit run --files <file>...` (ruff, shellcheck, bandit, gitleaks, YAML/JSON checks)
- Trigger evals (tests the *installed* copy): `python3 scripts/run-skill-evals.py <name> --runs 3`
- Local install: `bash install.sh`. It's an interactive TUI that installs for real, takes no flags, and needs a TTY
- There is no npm, pnpm, make, or pytest here. Don't invent test commands.

## Constraints
- Never: edit installed skill copies (`~/.claude/skills/`, `~/.agents/skills/`) from this repo
- Never: hand-edit `dist/`; regenerate it with `package_skill.py`
- Never: bypass the git hooks with `--no-verify`; fix what they report (CI re-runs both hook stages on every PR)
- Never: commit `*-workspace/`, `.asm-improver/`, `.claude/scheduled_tasks.lock`, secrets, `.env`, or `**/credentials*`
- Never: add non-runtime files under `skills/`; they ship with every installed copy. A skill's `docs/`, `evals/` and `tests/` go in `meta/<name>/`, mirroring the `skills/` path; eval fixtures go in `eval-fixtures/<name>/`
- Prefer SKILL.md frontmatter top-level keys `name`, `description`, `license`, `metadata`, with `version`, `effort`, `dependencies` (comma-separated string) and `compatibility` under `metadata`; older skills that keep `effort`, `dependencies` or `compatibility` at the top level are fine (released asm versions read `dependencies` only there)
- Never: commit or push without an explicit user request (drafting the message is fine)
- Ask first: adding to `.gitleaksignore`, `bandit-baseline.json` or an inline `# nosec`; a real secret is rotated, never baselined
- Ask first: destructive ops (`rm -rf`, `git reset --hard`, force-push, branch delete)
- Ask first: a change that touches more than one skill

## Conventions
- Every SKILL.md edit bumps `metadata.version` (patch for wording, minor for a new capability, major for a restructure), and the skill's row in the root `README.md` shows the same version, as does the `Version:` line of `meta/<name>/docs/README.md` when it has one
- Quote any frontmatter string containing `:` `#` `-` `<` `>` `|` `,` `&` `?` `!`
- `name` equals the skill's own directory name, suite children included (`skills/<umbrella>/<child>/`). Each suite SKILL.md validates and versions independently
- SKILL.md stays under 500 lines and 3000 words; overflow goes to `references/`
- `meta/<name>/docs/README.md` opens with the AI-skip HTML comment (copy it from any existing skill)
- A skill that mutates a git repo has a `## Repo Sync Before Edits (mandatory)` section. A skill that invokes another skill has a `## Dependency Preflight (mandatory)` section
- Small fix: make a minimal, targeted diff. Never rewrite a SKILL.md for a one-line change or refactor opportunistically
- New skill: run `init_skill.py`, fill in SKILL.md, move the scaffolded `docs/README.md` to `meta/<name>/docs/README.md`, validate, then add a CHANGELOG entry under `## Unreleased`
- Before creating a skill, grep `skills/*/SKILL.md` and `skills/*/*/SKILL.md` for one that already owns the behavior
- Renaming a skill: change the frontmatter `name`, the directory, and the `README.md` catalog references in the same commit
- Commits use Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`). Breaking changes go in the body, not the title

## Done when
- `quick_validate.py` exits 0 for every skill you touched
- `asm eval` gives an overall score above 85, and at least 8 in each of: structure, description, prompt-engineering, context-efficiency, safety, testability, naming. `license` scores 5 across the whole catalog by design, so never add per-skill LICENSE files
- `python3 scripts/validate-evals.py` passes whenever a `meta/*/evals/evals.json` changed

## Read when needed
- Contribution workflow and the eval runner: `CONTRIBUTING.md`
- What doesn't belong in agent instruction files: `skills/agent-config/references/anti-patterns.md`

## Token Efficiency
- Never re-read files you just wrote or edited. You know the contents.
- Never re-run commands to "verify" unless the outcome was uncertain.
- Don't echo back large blocks of code or file contents unless asked.
- Batch related edits into single operations. Don't make 5 edits when 1 handles it.
- Report results and blockers plainly.
- If a task needs 1 tool call, don't use 3.
