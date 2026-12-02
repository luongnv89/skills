# lstack

lstack is a Claude Code plugin with 21 first-party Agent Skills for everyday
engineering work: code review, test generation, documentation, diagrams,
CI pipelines, release shipping, repository cleanup, open-source readiness,
architecture documents and agent instruction files. Each skill is a plain-text
playbook: a `SKILL.md` with optional Markdown references and templates. The
plugin has no scripts, hooks, MCP servers, native agents or bundled binaries,
and it installs no packages when you install it.

Source: [github.com/luongnv89/skills](https://github.com/luongnv89/skills) ·
Homepage: [luongnv.com/skills](https://luongnv.com/skills/) · License: MIT

## Install

```bash
claude plugin marketplace add luongnv89/skills
claude plugin install lstack@lstack --scope user
```

Skills are namespaced, so call them as `/lstack:code-review`,
`/lstack:drawio-generator`, and so on. Claude also loads a skill on its own
when your request matches the skill's description. There is no `/lstack` entry
point. To update, run `claude plugin marketplace update lstack`, then
`claude plugin update lstack@lstack --scope user`.

The same marketplace offers **lstack-extras**, 33 more skills for product,
marketing, App Store, design/UX, agent fleets and machine setup, many with
helper scripts: `claude plugin install lstack-extras@lstack --scope user`.

## Before you run a skill

- **Some skills act as you.** They run your own `git`, `gh`, `twine` and
  `npm`, signed in however you set them up; no skill reads a sign-in itself.
  `cut-release` commits, tags, pushes, creates a GitHub release
  and publishes to PyPI and npm **without asking by default**; pass `--no-auto`
  to confirm each step. `auto-push` stages everything, commits and pushes once
  its sensitive-file and large-file scan passes. Other skills that push, delete
  branches or open PRs ask first.
- **Some skills install dev dependencies.** `test-coverage` installs missing
  coverage tools, and `cli-builder` adds CLI framework dependencies to the
  project it builds.
- **Data leaves your machine only where the table below says.** Model-provider
  traffic depends on your own Claude Code setup and is not listed. Third-party
  services have their own terms; lstack makes no promise about how they handle
  data. `opencode-runner` sends the task to OpenCode's free cloud models, which
  may use it for training.
- Some skills need external tools: `gh`, OpenCode or `asm`. The
  plugin bundles none of them. See each skill's `SKILL.md` for its
  prerequisites.

## What each skill runs, sends or fetches

"Your git remote" means `git fetch`/`pull` against the repository you are
working in. That is the only network access many skills make.

| Skill | Network destinations | Data sent | Actions taken as you | Tools it runs |
|---|---|---|---|---|
| agent-config | your git remote | none | none; writes local files only | git |
| auto-push | your git remote | all working-tree changes and the commit message | `git add`, commit and push, automatic once the safety scan passes | git |
| automation-ready | your git remote; plus whatever each skill you select lists in its own row | none from this skill; the selected skills' own rows apply | after you reply to its menu: pulls the starting branch once, creates a local `chore/automation-ready-<date>` run branch, and runs the skills you picked, each asking for its own approvals; with `commit`, one local commit per step; no push | git, asm (optional); the selected skills' own tools |
| cleanup-project | your git remote, GitHub API via `gh` | branch names; on confirmation, commits, branches and PR text | after one confirmation: delete remote branches, push main or archive branches, `gh pr create` | git, gh |
| cli-builder | your git remote; package registries when adding CLI framework dependencies | dependency names | local branch and commits only | git, pip, npm, go, `npx oclif`, project test runner |
| code-analysis-setup | your git remote; pre-commit hook repos and package registries, only for tools you approve; the generated CI fetches GitHub Actions, the tools, and advisory databases (OSV.dev, Semgrep registry rules if planned) when it runs | none from the skill; the generated dependency scans send package names and versions to the advisory service | after you approve the plan: appends hook entries, writes a CI workflow and baseline files, installs the approved tools and hooks, runs the hook once to time it; no commit or push | git, pre-commit, husky or lefthook, and the analyzers you approve (ruff, eslint, gitleaks, semgrep, osv-scanner and similar) |
| code-review | your git remote; Context7 MCP (optional) | library doc queries | local commits per cleanup category (cleanup mode); no push | git, knip, madge, ts-prune, vulture, jscpd, pylint and similar linters |
| comment-audit | GitHub API via `gh`, only for issues you approve; your git remote | issue titles and bodies, which quote the removed comments and their file paths | after you approve each plan: writes ADRs, files issues, deletes comments, adds a lint ratchet, and commits locally; no push | git, gh, the project's linter and test runner |
| cut-release | your git remote, GitHub API via `gh`, PyPI (`pypi.org` JSON API, `twine upload`), npm registry | release commits, tags, release notes, built packages, package lookups | **automatic by default**: commit, tag, push, `gh release create`, `twine upload`, `npm publish`; `--no-auto` asks first; never force-pushes. A registry that refuses the upload is skipped and reported | git, gh, curl, python -m build, twine, npm, your project's build |
| devops-pipeline | your git remote; generated hooks and CI fetch pre-commit hook repos, npm packages, and GitHub Actions when they run | none; the generated CI writes coverage to the job summary on GitHub | writes pre-commit and CI config, installs git hooks; no commit or push | git, pre-commit; generated hooks run prettier, eslint, tsc |
| diagram-generator | none | none | none | asm; routes to drawio-generator or excalidraw-generator |
| doc-manager | your git remote; your own health endpoint when the generated check script runs | a GET to your endpoint | creates a feature branch and writes docs; no commit unless asked | git, bash, mmdc (optional) |
| drawio-generator | your git remote, before writing into a repo | none | none | git |
| excalidraw-generator | your git remote, before writing into a repo | none | none | git |
| frontend-design | your git remote; optional browser for render checks | none | writes UI files after approval; runs your build, lint and test commands | git, project tooling |
| opencode-runner | OpenCode Zen (opencode.ai) and its free-model providers; your git remote | the task prompt, files passed with `--file`, and repository files OpenCode reads. Free models may use this data for training | OpenCode may edit files in the working directory; the skill does not commit | opencode, git |
| oss-ready | GitHub API via `gh repo view`; your git remote | the repository name (read-only) | creates a local branch; no commit or push | git, gh, python3 |
| readme-generator | your git remote | none | writes `README.md` and a backup of the old one; no commit unless asked | git |
| tad-generator | web search/fetch for technology research; your git remote | stack research queries; `tad.md` commits | commit, then push only after you approve | git, mmdc (optional) |
| test-coverage | npm registry if `npx jest`/`npx vitest` is not installed locally; package registries for coverage tools (pytest-cov, nyc, cargo-tarpaulin); your git remote | package names | creates a feature branch and commits new tests locally; installs missing coverage dev dependencies; no push | your test runner, git |
| verify-setup | your git remote; the package registries your project's own install command uses, only for an install you approve | none beyond your project's own install | after you approve the plan: writes `.claude/skills/verify/`, `.agents/skills/verify/`, a feature map and `.verify/`, runs your app's own commands three times, optionally adds one line to AGENTS.md; no commit or push | git, curl, your project's runtime and package manager; a browser tool only if already installed or you approve its install |

## Support

Report problems at
[github.com/luongnv89/skills/issues](https://github.com/luongnv89/skills/issues).
The full catalog, other install methods and contribution guide are in the
[repository README](https://github.com/luongnv89/skills#readme).
