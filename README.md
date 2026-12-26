<p align="center">
  <img src="docs/assets/logo/logo-icon.svg" alt="Agent Skills" width="120">
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs Welcome"></a>
  <a href="https://github.com/luongnv89/skills/releases"><img src="https://img.shields.io/github/v/release/luongnv89/skills?label=version" alt="Latest Release"></a>
  <a href="https://github.com/luongnv89/skills"><img src="https://img.shields.io/github/stars/luongnv89/skills?style=social" alt="GitHub Stars"></a>
</p>

# Install expert workflows for AI coding agents

One command drops a tested, versioned skill into your agent. No more ad-hoc prompts. The same rigorous steps run every time.

Skills are independent files. Works with Claude Code, Cursor, Windsurf, GitHub Copilot, OpenAI Codex, OpenCode, Google Antigravity (`install.sh:23`).

[**Browse catalog**](#skill-catalog) | [**Install**](#install)

---

## What's New in 8.1.0

This catalog release adds [agent-text-audit](skills/agent-text-audit/) 1.1.0, a new skill that audits the instructions a repo gives its coding agents (AGENTS.md, CLAUDE.md, rules, skills, docs): it turns each rule that can be checked into a lint, type or test before deleting its prose, and measures by blinded ablation which of the remaining text actually helps. [automation-ready](skills/automation-ready/) 1.1.1 now also checks a repo's open-source files (oss-ready, layer 6) and IDD config (init-idd, layer 7) and can set either up, and its missing-skill line for `init-idd` now installs it from `luongnv89/idd`. [codebase-optimizer](skills/codebase-optimizer/) 1.2.0 asks what a missed target would take before giving up, steps up to bigger changes when small ones stop paying off, slows down when too many attempts are reverted, logs what it could not do in `IMPOSSIBLE.md`, and now catches changes that break public signatures or turn a passing test into a failing one. [cli-builder](skills/cli-builder/) 1.5.0 lays out output for narrow terminals such as a phone's, and [cut-release](skills/cut-release/) 4.0.1 runs its release-tool check under bash so zsh can no longer skip it. The catalog now has 55 skills. This release is minor: it adds one skill and new capabilities, with no breaking change. Individual skills keep their own versions; the catalog release does not reset them to 8.1.0.

**Upgrading from 8.0.0:**

- Nothing breaks: no skill is removed or renamed, and skills you already installed keep working.
- `asm`, `install.sh`, `remote-install.sh` and `npx skills` users: add agent-text-audit with `asm install github:luongnv89/skills:skills/agent-text-audit` or `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill agent-text-audit`, and reinstall automation-ready, codebase-optimizer, cli-builder and cut-release to get the updates; skills you already installed are unchanged until then.
- automation-ready's layer 7 runs `init-idd`, which lives in [luongnv89/idd](https://github.com/luongnv89/idd). If the survey reports it missing, install it with `asm install github:luongnv89/idd:skills/init-idd -p claude --yes`.
- Contributors: the repo now has pre-commit and pre-push quality gates (ruff, shellcheck, bandit, gitleaks, YAML/JSON checks) that CI re-runs on every PR. Run `pre-commit install && pre-commit install --hook-type pre-push` once per clone (see [CONTRIBUTING.md](CONTRIBUTING.md#development-setup)).

**Earlier upgrade guidance (from 7.1.0):**

- **Action needed:** if you installed the lstack plugins, run `claude plugin uninstall lstack@lstack` and `claude plugin uninstall lstack-extras@lstack`, then `claude plugin marketplace remove lstack`. Those plugins no longer exist and get no further updates.
- Reinstall the skills you use with `asm install github:luongnv89/skills` or `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill <name>`, restart Claude Code, and call them as `/<skill>` instead of `/lstack:<skill>` or `/lstack-extras:<skill>`, for example `/codebase-optimizer` instead of `/lstack-extras:codebase-optimizer`.
- `asm install github:luongnv89/skills:extras/<name>` paths become `github:luongnv89/skills:skills/<name>`.
- If you load skills for one session with `--plugin-dir`, stop: `skills/` and `extras/` no longer hold a plugin manifest. Install the skills instead.
- ZIP and Codex users: this release attaches no lstack ZIP. Install with `npx skills` or `asm`; the ZIPs on v7.1.0 and earlier releases do not get these updates.
- `install.sh`, `remote-install.sh` and `npx skills` users: add automation-ready with `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill automation-ready`, and reinstall logo-designer to get the concept board; skills you already installed are unchanged until then.
- Contributors: `extras/` is gone. New skills go in `skills/<name>/`, and the install, validation and eval scripts read `skills/` only.
- The plugin, ZIP and `--plugin-dir` steps in the earlier guidance below apply to releases before 8.0.0 only.

**Earlier upgrade guidance (from 7.0.0):**

- Claude Code plugin users: run `claude plugin marketplace update lstack`, `claude plugin update lstack@lstack --scope user` and `claude plugin update lstack-extras@lstack --scope user`, then restart Claude Code to get 0.13.0 with codebase-optimizer (`/lstack-extras:codebase-optimizer`) and the Dockerfile caching and hooked-title updates.
- ZIP and Codex users: download `lstack-0.13.0.zip`, `lstack-claude-0.13.0.zip` or `lstack-codex-0.13.0.zip` from the [v7.1.0 release](https://github.com/luongnv89/skills/releases/tag/v7.1.0) and install them as before; each holds the 20 core skills. codebase-optimizer ships helper scripts, so it installs with `install.sh` or the lstack-extras plugin.
- `install.sh`, `remote-install.sh` and `npx skills` users: add codebase-optimizer with `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill codebase-optimizer`, and reinstall devops-pipeline, codebase-modernizer, code-analysis-setup, readme-generator, seo-ai-optimizer and any launch, landing or store skill you use to get the updates; skills you already installed are unchanged until then.
- Workflows generated by an earlier devops-pipeline are unchanged. If your repo builds a Docker image, run devops-pipeline's CI Speed Audit to check the Dockerfile for layer caching and add the GitHub Actions build cache.

**Earlier upgrade guidance (from 6.0.0):**

- **Action needed:** run `/cut-release` (`/lstack:cut-release` for plugin users) instead of `/ship` to cut a release; `/cut-release --no-auto` keeps step-by-step confirmations. Remove the old installed `ship` copy, which reinstalling does not remove and which competes with Claude Code's built-in `/ship`.
- Claude Code plugin users: run `claude plugin marketplace update lstack`, `claude plugin update lstack@lstack --scope user` and `claude plugin update lstack-extras@lstack --scope user`, then restart Claude Code to get 0.12.0 with cut-release, code-analysis-setup, comment-audit and verify-setup.
- ZIP and Codex users: download `lstack-0.12.0.zip`, `lstack-claude-0.12.0.zip` or `lstack-codex-0.12.0.zip` from the [v7.0.0 release](https://github.com/luongnv89/skills/releases/tag/v7.0.0) and install them as before; each holds the 20 core skills.
- `install.sh`, `remote-install.sh` and `npx skills` users: add the new and renamed skills with `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill cut-release --skill code-analysis-setup --skill comment-audit --skill verify-setup`, and reinstall code-review, test-coverage, devops-pipeline, frontend-design and any search, launch or design skill you use to get the updates; skills you already installed are unchanged until then.
- Rust pre-commit configs generated by an earlier devops-pipeline run `cargo audit` in a way that can overwrite the git index during a commit. Regenerate them, or prefix the hook's entry as `references/precommit-configs.md` shows; `git read-tree HEAD` repairs an overwritten index.

**Earlier upgrade guidance (from 5.1.0):**

- **Action needed:** to write or rewrite a README, use readme-generator (`/lstack:readme-generator` for plugin users) instead of landing-page-generator, which now only reads the README as a brief. If the retired `readme-to-landing-page` skill is still installed, remove it so it does not compete for README triggers.
- Claude Code plugin users: run `claude plugin marketplace update lstack`, `claude plugin update lstack@lstack --scope user` and `claude plugin update lstack-extras@lstack --scope user`, then restart Claude Code to get 0.11.0 and readme-generator.
- ZIP and Codex users: download `lstack-0.11.0.zip`, `lstack-claude-0.11.0.zip` or `lstack-codex-0.11.0.zip` from the [v6.0.0 release](https://github.com/luongnv89/skills/releases/tag/v6.0.0) and install them as before; each holds the 17 core skills.
- `install.sh`, `remote-install.sh` and `npx skills` users: add readme-generator with `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill readme-generator`, and reinstall landing-page-generator and devops-pipeline to get the updates; skills you already installed are unchanged until then.
- CI generated by an earlier devops-pipeline keeps uploading to Codecov. Regenerate it to get coverage in the job summary and drop the `id-token: write` permission.

**Earlier upgrade guidance (from 5.0.0):**

- Claude Code plugin users: run `claude plugin marketplace update lstack`, `claude plugin update lstack@lstack --scope user` and `claude plugin update lstack-extras@lstack --scope user`, then restart Claude Code to get 0.10.0.
- ZIP and Codex users: download `lstack-0.10.0.zip`, `lstack-claude-0.10.0.zip` or `lstack-codex-0.10.0.zip` from the [v5.1.0 release](https://github.com/luongnv89/skills/releases/tag/v5.1.0) and install them as before.
- `install.sh`, `remote-install.sh` and `npx skills` users: reinstall test-coverage, logo-designer, devops-pipeline and ship to get the updates; skills you already installed are unchanged until then.
- CI generated by an earlier devops-pipeline that uploads with `CODECOV_TOKEN` keeps working. Regenerate it to switch to OIDC, then you can delete the secret.

**Earlier upgrade guidance (from 4.4.0):**

- If you installed lstack as a Claude Code plugin and use any skill outside its 16-skill engineering core, such as idea-validator, product-launch or issue-work-loop, run `claude plugin marketplace update lstack` and `claude plugin update lstack@lstack --scope user`, then `claude plugin install lstack-extras@lstack --scope user` to get the 32 skills that moved. Restart Claude Code, then call them as `/lstack-extras:<skill>` instead of `/lstack:<skill>`, for example `/lstack-extras:idea-validator`.
- If you load lstack for one session with `--plugin-dir`, add a second `--plugin-dir` pointing at your checkout's `extras/` folder: `claude --plugin-dir /absolute/path/to/checkout/skills --plugin-dir /absolute/path/to/checkout/extras`.
- ZIP and Codex users: `lstack-0.9.0.zip`, `lstack-claude-0.9.0.zip` and `lstack-codex-0.9.0.zip` from the [v5.0.0 release](https://github.com/luongnv89/skills/releases/tag/v5.0.0) hold the 16 core skills. Install the other 32 with `install.sh` or `remote-install.sh` (see [Install](#install)), which still offer all 48.
- `install.sh`, `remote-install.sh` and `npx skills` users are unaffected: skills install as before, and skills you already installed are unchanged until you reinstall them.

**Earlier upgrade guidance (from 4.3.0):**

- Add the new skills: `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill hc-agent --skill agent-profile`. Skills you already installed are unchanged; reinstall them to get the updates.
- If you installed lstack from this repository's marketplace, run `claude plugin marketplace update lstack`, then `claude plugin update lstack@lstack --scope user`, and restart Claude Code to get 0.8.0. ZIP users download `lstack-0.8.0.zip`, `lstack-claude-0.8.0.zip` or `lstack-codex-0.8.0.zip` from the [v4.4.0 release](https://github.com/luongnv89/skills/releases/tag/v4.4.0) and install them as before.
- Contributors: each skill's `docs/README.md`, `evals/` and `tests/` moved from `skills/<name>/` to `meta/<name>/`, mirroring the `skills/` path (suite children: `meta/<umbrella>/<child>/`), so the `skills/` plugin folder now holds 425 files, under the plugin directory's 512-file limit. Put them in `meta/<name>/`, never inside `skills/`; eval fixtures still go in `eval-fixtures/<name>/`, and `files` entries still read `../../eval-fixtures/<name>/` (see [CONTRIBUTING.md](CONTRIBUTING.md)).

**Earlier upgrade guidance (from 4.2.0):**

- Add user-test, product-launch and rex-agent: `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill user-test --skill product-launch --skill rex-agent`.

**Earlier upgrade guidance (from 4.1.0):**

- Add github-pages-publish: `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill github-pages-publish`.
- Contributors: put eval input fixtures in `eval-fixtures/<skill>/`, never under `skills/`, and point `evals/evals.json` `files` entries at `../../eval-fixtures/<skill>/` (see [CONTRIBUTING.md](CONTRIBUTING.md)).

**Earlier upgrade guidance (from 4.0.0):**

- If you load lstack from a clone with `--plugin-dir`, point it at the clone's `skills/` folder instead of the repository root: `claude --plugin-dir /absolute/path/to/checkout/skills`. ZIP downloads install as before.
- If you installed lstack from this repository's marketplace, run `claude plugin marketplace update lstack`, then `claude plugin update lstack@lstack --scope user`, and restart Claude Code.

**Earlier upgrade guidance (from 3.0.0):**

- Install [**ship**](meta/cut-release/docs/README.md): `npx skills@1.7.0 add https://github.com/luongnv89/skills --skill ship`, then replace `/release-manager` invocations with `/ship`. The skill has since been renamed `cut-release` (#694): install it with `--skill cut-release` and run `/cut-release`.
- Review and remove the obsolete installed `release-manager` copy yourself; reinstalling does not remove it automatically, and both names can compete for triggers.
- `/ship [X.Y.Z|major|minor|patch]` runs autonomously by default. Use `/ship --no-auto` to keep step-by-step confirmations.

**Earlier upgrade guidance (from 2.0.0):**

- `herdr-agent-comms` is now [**herdr-agent**](skills/herdr-agent/). Reinstall under the new name and update prompts; installers do not automatically remove the old installed copy, which can still trigger.
- `plan-to-issues` moved to [luongnv89/idd](https://github.com/luongnv89/idd); see the [installation note](#product-planning). Its epic output is now a static plan map with status maintained through native GitHub sub-issues. Update parsers expecting `- [x] #N — <id>` to accept `- #N — <id>`.
- [**cleanup-project**](meta/cleanup-project/docs/README.md#migrating-from-branch-inspector) replaces `branch-inspector`. `convert-documents-to-markdown`, `fork-upstream-sync`, `opencode-sandbox`, `opencode-handoff`, `subagent-creator`, and the `website-cloner` suite are retired from this catalog. Existing installed copies are not automatically removed.

See [CHANGELOG.md](CHANGELOG.md) for the full release history.

---

## Install

> Validate this runbook: `./scripts/validate-install.sh --check`

Every skill lives in [`skills/`](skills/), one folder per skill (suite children one level down).
Install one, several or all of them with `npx skills`, agent-skill-manager, or the install scripts below.

Some skills edit files, commit and push, install tools, call APIs or open GitHub
issues and PRs, each behind its own approval gates.
[skills/README.md](skills/README.md#what-each-skill-runs-sends-or-fetches) lists what
each skill runs, sends or fetches.

### npx skills (any agent)

Pick one, several, or the whole catalog:

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill code-review
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill code-review --skill auto-push --skill test-coverage
npx skills@1.7.0 add https://github.com/luongnv89/skills
```

### agent-skill-manager

Use [agent-skill-manager](https://github.com/luongnv89/agent-skill-manager) (`asm`) for a single TUI/CLI across agents:

```bash
npm install -g agent-skill-manager
asm install github:luongnv89/skills
```

```bash
asm search   # find by name or description
asm list     # show installed skills
```

<details>
<summary>Other install methods</summary>

**Remote (no clone)**

```bash
curl -sSL https://raw.githubusercontent.com/luongnv89/skills/main/remote-install.sh | bash
```

Non-interactive:

```bash
curl -sSL https://raw.githubusercontent.com/luongnv89/skills/main/remote-install.sh | bash -s -- \
  --skills "code-review,auto-push" --tools "Claude Code" --scope global
```

**Clone + local**

```bash
git clone https://github.com/luongnv89/skills.git
cd skills && bash install.sh
```

</details>

---

## How It Works

```mermaid
graph TD
    A[User request or trigger phrase] --> B[Agent matches skill name]
    B --> C[Loads SKILL.md + references/]
    C --> D[Follows exact steps + templates]
    D --> E[Quality gates + artifacts]
    E --> F[Report / plan / files / PR links]
```

A skill is a self-contained playbook: frontmatter metadata, instructions, optional scripts, and reference docs. The installer copies it to the right path for your agent.

---

## Key Features

| Feature | What you get |
|---|---|
| Standalone | Any mix installs cleanly; zero shared runtime |
| Versioned | Per-skill semver + catalog release history |
| Structured | Steps, templates, checklists, self-validation |
| Tool-agnostic | Same skill works in Claude Code, Cursor, Windsurf, Codex, Copilot |
| Scannable | Tables, diagrams, short outputs |
| Suite support | Multi-phase products (e.g. diagram-generator) with independent phases |

---

## Skill Catalog

Every skill is standalone. Install one or many.

Use:

```bash
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill <name>
```

### Find by Situation

Not sure what you need? Pick the moves that fit where your project is, in this order. [**Which skill, when**](docs/which-skill.md) explains the method, with examples from "beginning of a project" to "handing it over".

| Move | When you think | Try first |
|---|---|---|
| Understand | "I don't know what state this is in" | [codebase-modernizer](skills/codebase-modernizer/) |
| Decide | "What should I do? Is it worth it?" | [product-planner](skills/product-planner/) |
| Clear | "Too much junk in the way" | [cleanup-project](skills/cleanup-project/) |
| Protect | "If I break something, will I notice?" | [automation-ready](skills/automation-ready/) |
| Change | "Build it, fix it, make it faster" | [codebase-optimizer](skills/codebase-optimizer/), or issue-resolver from [luongnv89/idd](https://github.com/luongnv89/idd) |
| Prove | "Can people rely on it?" | [user-test](skills/user-test/) |
| Explain | "Would a newcomer understand it?" | [readme-generator](skills/readme-generator/) |
| Ship | "Get it out" | [cut-release](skills/cut-release/) |
| Reach | "It works, but nobody knows" | [product-launch](skills/product-launch/) |

### Find by Task

One skill to invoke per task. The task skills call the related skills for you. In the two
web task skills, evidence is captured once, the live scan runs at most once, overlapping checks
are skipped where the member supports skip-checks, and remaining overlaps are merged into one
row per defect.

| Task | Invoke | It runs |
|---|---|---|
| Optimize a website/app design | [**design-optimizer**](skills/design-optimizer/) | dont-make-me-think · ux-ax-review · viral-product-evaluator · website-agent-readiness, then frontend-design only if you opt in to apply fixes |
| Optimize for SEO, AI-bot or app-store search | [**search-optimizer**](skills/search-optimizer/) | Web: seo-ai-optimizer · website-agent-readiness · viral-product-evaluator. App store: aso-marketing · viral-product-evaluator |
| Take an idea to a build plan | [**product-planner**](skills/product-planner/) | idea-validator → prd-generator → (brand-name-checker) → tad-generator → tasks-generator, resuming from the furthest existing artifact |
| Review or improve code | [**code-review**](skills/code-review/) | One skill, five modes: review, perf, clean, slop, cleanup |
| Make a repo ready for agent automation | [**automation-ready**](skills/automation-ready/) | Surveys the repo, then runs only the steps you pick: devops-pipeline → code-analysis-setup → verify-setup → agent-config → test-coverage → oss-ready → init-idd |
| Draw a diagram | [**diagram-generator**](skills/diagram-generator/) | Routes to drawio-generator or excalidraw-generator |

These other task areas don't have a task skill. Each skill in them stands alone, so invoke them in this order:

| Task | Skills, in order |
|---|---|
| Prepare an app store submission | aso-marketing → appstore-assets → appstore-review-checker |
| Harden and ship a repo | security-setup → devops-pipeline → cut-release (auto-push and cleanup-project for day-to-day work) |
| Open-source a project | oss-ready → readme-generator → doc-manager → landing-page-generator → github-pages-publish |
| Brand and launch | brand-name-checker → logo-designer → landing-page-generator → github-pages-publish → product-launch → marketing-video |
| Run an agent fleet | herdr-agent (Herdr TUI) *or* hc-agent (Herdr desktop app) *or* rex-agent *or* tmux-agent-comms (alternative backends) · issue-work-loop (Herdr TUI or desktop app) · issue-resolver-all (Rex) · opencode-runner · agent-profile |

### Find by Category

| Category | What it covers |
|---|---|
| [Code Quality](#code-quality) | Reviews, cleanup, testing, optimization, usability |
| [Shipping](#shipping) | Auto push, repo cleanup, automation readiness, static analysis, pipelines, releases, GitHub Pages publishing, security hardening |
| [Product Planning](#product-planning) | Validation, PRDs, architecture, tasks, naming, launch planning |
| [Career Research](#career-research) | Tailored job discovery with employer/product due diligence |
| [Frontend & Design](#frontend--design) | UIs, logos, diagrams, design optimization |
| [Documentation](#documentation) | Docs gen, READMEs, SEO, OSS prep, agent config, agent-text audit |
| [App Store](#app-store) | ASO, screenshots and creative assets, review compliance |
| [Tooling](#tooling) | CLIs, installers, local models, agent comms |

### Code Quality

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**code-review**](skills/code-review/) | 2.12.0 | high | Review or improve code — 5 modes: bugs/security, performance, clean-code audit, slop audit, slop cleanup |
| [**comment-audit**](skills/comment-audit/) | 1.1.1 | high | Sort every code comment as Tautology, Excuse, Stale or Decision Record; delete, file issues, write ADRs and ratchet a comment ban, each after your approval |
| [**codebase-modernizer**](skills/codebase-modernizer/) | 1.7.0 | max | Whole-repo audit + phased, testable plan to modernize a stale or messy codebase |
| [**codebase-optimizer**](skills/codebase-optimizer/) | 1.4.0 | max | Push a repo toward 100x speed, half the lines, a property test per past bug fix and proved-or-refuted invariants, in atomic commits that keep tests green, with a measured six-section report; asks what a missed target would take before giving up, and logs the rest in `IMPOSSIBLE.md` |
| [**test-coverage**](skills/test-coverage/) | 1.12.0 | low | Target untested branches and edge cases, or purge useless, slow and flaky tests |
| [**user-test**](skills/user-test/) | 1.2.0 | high | Launch an app, API or CLI and test every feature as a real user; log bugs, perf and UX issues with evidence; fix and verify simple ones; report with a plan |
| [**verify-setup**](skills/verify-setup/) | 1.1.0 | high | Write a repo-local verify skill that boots and drives your web app, API or CLI end to end, with a feature map as its pass/fail rubric; run it three times and report flaky steps |
| [**dont-make-me-think**](skills/dont-make-me-think/) | 1.8.1 | medium | Usability review using Krug's principles |
| [**ux-ax-review**](skills/ux-ax-review/) | 1.5.0 | high | Evidence-backed human UX + AI/search AX audit and approval-gated improvement plan |

**`code-review` has five modes** — pick by intent or pass `mode:<name>`:

| I want to... | Mode | It... |
|---|---|---|
| Find bugs, security, or quality issues in a diff | `review` (default) | reads + reports prioritized findings |
| Make code faster / fix perf bottlenecks | `perf` | reads + reports performance fixes |
| Audit readability/standards vs the Clean Code cheat sheet | `clean` | writes an audit report (`CLEAN_CODE_AUDIT.md`) |
| Know how much AI slop there is and what can go, before changing anything | `slop` | writes an audit report (`SLOP_AUDIT.md`) |
| Actually apply cleanup / refactor out AI slop & cruft | `cleanup` | **writes code** (8-subagent refactor) |

**`code-review` or `codebase-modernizer`?** Scope decides. `code-review` inspects a diff, a PR, or a
file set and reports findings. `codebase-modernizer` audits the *whole repo* across all ten
dimensions — including dependency and runtime currency, which nothing else here covers — and converts
the findings into a phased sprint plan with milestones. It is read-only: dependency upgrades become
planned tasks with migration steps, never a bulk `npm update`. Reach for it when returning to a
neglected project or untangling one that has drifted.

Adjacent skills: **test-coverage** (generate tests for untested branches) · **user-test** (run the app and test it as a user) · **verify-setup** (a repo-local harness agents run before every commit) · **dont-make-me-think** (usability/UX review).

### Shipping

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**auto-push**](skills/auto-push/) | 1.2.3 | low | Commit message + stage + push with secret and size checks |
| [**automation-ready**](skills/automation-ready/) | 1.3.0 | high | Audit past agent sessions for slow tool calls, compute limits and failure evals, or: Survey a repo's hooks and CI, static analysis, verify skill, AGENTS.md, tests, open-source files and IDD config; propose steps from what it finds, then run the setup skills you pick in dependency order, with optional per-step commits |
| [**cleanup-project**](skills/cleanup-project/) | 1.2.0 | high | Review uncommitted changes, update ignore files, delete merged branches locally and on origin, end on clean main; or bulk-close useless issues and PRs |
| [**code-analysis-setup**](skills/code-analysis-setup/) | 1.1.0 | high | Plan a free static-analysis layer (lint, SAST, secrets, deps) across one or more repos, then merge it into existing hooks and CI after approval, with baselines and a timed hook |
| [**devops-pipeline**](skills/devops-pipeline/) | 2.11.0 | medium | Pre-commit + lean, fast GitHub Actions quality gates, and cutting Actions minutes |
| [**github-pages-publish**](skills/github-pages-publish/) | 1.2.0 | high | Publish or update a static site on GitHub Pages via GitHub Actions in any repo; URL returned only after a live check |
| [**security-setup**](skills/security-setup/) | 1.6.5 | high | Local pre-commit secret scans, dep checks, static analysis, gated CI |
| [**cut-release**](skills/cut-release/) | 4.1.0 | max | Autonomous release: version bumped everywhere, changelog, docs and landing page, tag, GitHub release, publish |

### Product Planning

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**product-planner**](skills/product-planner/) | 1.2.1 | high | One run from idea to sprint tasks: idea-validator → prd-generator → tad-generator → tasks-generator, resuming from existing files |
| [**idea-validator**](skills/idea-validator/) | 1.11.0 | max | Market, feasibility, competitor checks for ideas |
| [**viral-product-evaluator**](skills/viral-product-evaluator/) | 1.9.0 | high | Score codebase + landing page vs 32 viral principles |
| [**product-launch**](skills/product-launch/) | 1.8.0 | high | Pick launch sites from 50 (Product Hunt, HN, Reddit, directories) for a product, then write setup guides, posts and pitches after you approve the plan; submits to Product Hunt through its MCP only after you approve the preview |
| [**marketing-video**](skills/marketing-video/) | 1.6.0 | high | Strategy-first launch, release, promo and product videos for X, TikTok, Reels and YouTube: brief, hook, script gate, the product page's features and screenshots first, then free AI voice and HTML scenes rendered to per-platform cuts with captions; never posts |
| [**bloodshot-video**](skills/bloodshot-video/) | 1.0.0 | high | 3D films in code on an Apple Silicon Mac with the open-source Bloodshot engine: path-traced objects, real product screens, liquid effects and synthesized sound, from tested templates through two approval gates to a checked MP4, landscape or vertical |
| [**country-city-video**](skills/country-city-video/) | 1.1.1 | high | 20-second montage (or vertical reel) of a country, region or city: shot list, AI or Wikimedia Commons images, local-language title cards, accelerating cuts, public-domain music and full credits |
| [**brand-name-checker**](skills/brand-name-checker/) | 1.9.0 | max | Trademark, domain, social, registry conflicts |
| [**prd-generator**](skills/prd-generator/) | 1.7.1 | max | Structured PRD from idea or validate notes |
| [**tad-generator**](skills/tad-generator/) | 1.8.3 | max | Technical architecture document from PRD |
| [**tasks-generator**](skills/tasks-generator/) | 1.7.1 | max | Sprint tasks and plan from PRD |

> **`plan-to-issues` moved to [luongnv89/idd](https://github.com/luongnv89/idd)** (idd#502), next to the `issue-creator` it depends on: `asm install https://github.com/luongnv89/idd --skill plan-to-issues`, or the idd Claude Code plugin.

### Career Research

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**ai-job-scout**](skills/ai-job-scout/) | 1.2.2 | high | Rank open AI roles for a candidate; verify location and application links; assess each company's product, project, and technical interest with cited evidence; filterable HTML report for larger searches |

### Frontend & Design

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**frontend-design**](skills/frontend-design/) | 1.6.1 | high | Production UIs with usability-first approach |
| [**logo-designer**](skills/logo-designer/) | 1.12.0 | medium | 7 SVG logo variants plus PNG exports from project context |
| [**diagram-generator**](skills/diagram-generator/) | 1.5.1 | high | One entry point for diagrams — routes to draw.io XML or Excalidraw JSON |
| [**design-optimizer**](skills/design-optimizer/) | 1.4.0 | high | One run to optimize a website/app design: usability, UX/AX, virality, agent readiness, opt-in fixes |

**Diagram generator engines** (install the umbrella or a single engine):

| Engine | Version | What it does |
|---|---|---|
| drawio-generator | 1.5.2 | draw.io XML — precise, editable, C4, swimlanes |
| excalidraw-generator | 1.6.2 | Excalidraw JSON — hand-drawn, sketch, wireframes |

### Documentation

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**doc-manager**](skills/doc-manager/) | 2.2.2 | medium | Generate/update docs to match code, cited to path:line, never invented |
| [**readme-generator**](skills/readme-generator/) | 1.2.1 | high | Write or rewrite a README onboarding-first: pitch, install, the most common use with its output, then every detail |
| [**landing-page-generator**](skills/landing-page-generator/) | 2.3.1 | high | Landing pages: marketing copy from a brief or a README (read only), with privacy, terms, changelog, and docs pages, built as HTML with frontend-design |
| [**simulation-showcase**](skills/simulation-showcase/) | 1.1.0 | high | Product site whose home page is only a simulation: the problem, getting the product, using it, solved; captured from a real run, for CLIs, web apps, APIs and libraries. How it works, docs, changelog and contact go on their own pages |
| [**search-optimizer**](skills/search-optimizer/) | 1.4.0 | high | One run to optimize SEO, AI-bot and app-store search: web or store branch, one merged report |
| [**seo-ai-optimizer**](skills/seo-ai-optimizer/) | 1.11.0 | high | Technical SEO + AI-bot directives |
| [**website-agent-readiness**](skills/website-agent-readiness/) | 1.6.0 | high | Scan a live site for agent readiness, plan the gaps, file them as issues |
| [**oss-ready**](skills/oss-ready/) | 1.5.1 | low | Add OSS files and templates |
| [**agent-config**](skills/agent-config/) | 2.4.0 | medium | AGENTS.md by default (CLAUDE.md on request), shadow-checked and evidence-pruned |
| [**agent-text-audit**](skills/agent-text-audit/) | 1.3.0 | high | Audit all agent-facing text (AGENTS.md, rules, skills, docs): turn rules into lints and tests, delete restated prose, and prune the rest by a blinded ablation whose rule is registered before any run |

### App Store

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**aso-marketing**](skills/aso-marketing/) | 1.9.1 | max | App Store + Google Play keyword and metadata optimization |
| [**appstore-assets**](skills/appstore-assets/) | 1.7.0 | high | Upload-ready App Store screenshots and creative assets for iPhone, iPad and Mac, including looping header and search videos, from code or a landing page |
| [**appstore-review-checker**](skills/appstore-review-checker/) | 1.9.0 | high | Pre-submission audit vs Apple guidelines |

### Tooling

| Skill | Version | Effort | What it does |
|---|---|---|---|
| [**cli-builder**](skills/cli-builder/) | 1.6.0 | high | 5-step CLI tool builder with approval gates and btop-inspired output |
| [**ollama-optimizer**](skills/ollama-optimizer/) | 1.4.2 | medium | Hardware-aware Ollama tuning |
| [**install-script-generator**](skills/install-script-generator/) | 2.5.0 | high | Cross-platform install.sh with env detection |
| [**opencode-runner**](skills/opencode-runner/) | 1.7.2 | medium | Delegate work to opencode free cloud models |
| [**agent-profile**](skills/agent-profile/) | 1.2.0 | medium | Run a task with a saved agent profile (harness, harness profile, model, thinking level) built from the CLIs installed on this machine |
| [**herdr-agent**](skills/herdr-agent/) | 3.4.0 | medium | Manage Herdr TUI agent fleets: tile panes, message/wait/read, steer, `help` |
| [**hc-agent**](skills/hc-agent/) | 1.1.0 | medium | Manage Herdr desktop app agent fleets via hc and herdr-app: split, prompt/wait/read, steer, `help` |
| [**rex-agent**](skills/rex-agent/) | 1.3.0 | medium | Manage Rex agent fleets: delegate or hand off to agents in columns, splits or tabs on any mcc profile; prompt/wait/read via program status, steer, `help` |
| [**issue-work-loop**](skills/issue-work-loop/) | 1.11.0 | max | Resolve one GitHub issue via a Herdr (TUI or desktop app) implementer→reviewer loop until CLEAN |
| [**issue-resolver-all**](skills/issue-resolver-all/) | 1.2.0 | max | Clear a repo's open issues, or a listed set: triage, dependency waves, parallel auto-pilot sessions in a Rex fleet |
| [**tmux-agent-comms**](skills/tmux-agent-comms/) | 2.6.0 | medium | Spawn, message, read CLI agents in tmux |
| [**dev-machine-setup**](skills/dev-machine-setup/) | 0.12.0 | high | Gap-driven dev machine setup/tune-up across macOS, Linux, Windows, including how long coding agents keep their history |

---

## Suite Folders

Most skills are `skills/<name>/`. Multi-phase products live under a suite folder: umbrella at `skills/<umbrella>/` + phases at `skills/<umbrella>/<phase>/`.

Current suite: [diagram-generator](skills/diagram-generator/) (draw.io + Excalidraw engines behind one router). Install the umbrella or any child. Installers discover both levels.

Task orchestrators ([design-optimizer](skills/design-optimizer/), [search-optimizer](skills/search-optimizer/), [product-planner](skills/product-planner/)) stay flat at `skills/<name>/`. Their members are ordinary top-level skills, and a member can belong to more than one task: viral-product-evaluator and website-agent-readiness serve both design and search. Each orchestrator checks for its members in a Dependency Preflight and tells you how to install any that are missing.

Mirror the layout for your own multi-skill products.

---

## Project docs

| Doc | Purpose |
|---|---|
| [docs/which-skill.md](docs/which-skill.md) | Which skills to run, in what order, for any project situation |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribute skills; structure and versioning |
| [docs/guide-building-agent-skills.md](docs/guide-building-agent-skills.md) | Authoring guide (plan → write → validate → distribute) |
| [docs/brand_kit.md](docs/brand_kit.md) | Logo files, colors, typography |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Doc ambiguity resolutions |
| [docs/cleanup-audit.md](docs/cleanup-audit.md) | What each skill leaves behind and how it cleans up |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Install/setup validation fixes |
| [docs/archive/](docs/archive/) | Historical work notes (not current product docs) |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [SECURITY.md](SECURITY.md) | Vulnerability reporting |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community standards |

## FAQ

**Do I need every skill?**  
No. Pick only what you need. All are independent.

**Which agents work?**  
Any that load external skill files. Installer tools (`install.sh:23`): Claude Code, Cursor, Windsurf, GitHub Copilot, OpenAI Codex, OpenCode, Google Antigravity.

**How do I make my own?**  
Follow [CONTRIBUTING.md](CONTRIBUTING.md), [docs/guide-building-agent-skills.md](docs/guide-building-agent-skills.md), or patterns from existing skills.

**Do skills change my runtime code?**  
No. They only guide the agent during development.

---

<details>
<summary><b>Supported Tool Paths</b> (`install.sh:218-321`)</summary>

| Tool | Global | Project |
|---|---|---|
| Claude Code | `~/.claude/skills/<skill>/` | `.claude/skills/<skill>/` |
| Cursor | `~/.agents/skills/<skill>/` + `.cursor/rules/<skill>.mdc` | same |
| Windsurf | `~/.agents/skills/<skill>/` + `.windsurf/rules/<skill>.md` | same |
| GitHub Copilot | `~/.agents/skills/<skill>/` + `.github/instructions/<skill>.instructions.md` | same |
| OpenAI Codex | `~/.agents/skills/<skill>/` + `~/.codex/AGENTS.md` | same |
| OpenCode | `~/.agents/skills/<skill>/` | same |
| Google Antigravity | `~/.agents/skills/<skill>/` | same |

</details>

<details>
<summary><b>Project Structure</b></summary>

```
.
├── skills/                  # Every skill, one folder each
│   ├── <name>/
│   │   ├── SKILL.md         # Required: frontmatter + instructions
│   │   ├── references/      # Loaded on demand
│   │   ├── agents/          # Optional subagent prompts
│   │   └── scripts/         # Optional helpers
│   ├── <umbrella>/<child>/  # Suite children (install.sh discover_skills)
│   └── README.md            # Catalog listing and data-handling table
├── meta/<name>/             # Non-runtime files, kept out of installed copies
│   ├── docs/README.md       # Human-facing docs
│   ├── evals/evals.json     # Trigger/behavior suites
│   └── tests/               # Tests for the skill's scripts
├── eval-fixtures/<name>/    # Eval input fixtures
├── scripts/                 # Validation and eval runners
├── docs/                    # GitHub Pages site, guides, brand assets
├── examples/                # Worked examples (logo-designer case study)
├── .claude/agents/          # Maintainer subagents for this repo
└── install.sh / remote-install.sh
```
</details>

<details>
<summary><b>Acknowledgements</b></summary>

- frontend-design draws from Anthropic's patterns.
- Many skills follow the conventions established in the skill-creator lineage.
</details>

---

<p align="center">
  <a href="https://luongnv.com">Website</a> ·
  <a href="https://github.com/luongnv89/claude-howto">Claude How-To</a> ·
  <a href="https://medium.com/@luongnv89">Blog</a>
</p>
