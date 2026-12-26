# Skills

Every skill in this catalog lives here, one folder per skill: 58 first-party Agent Skills for
engineering work (code review, tests, docs, diagrams, CI, releases, repository
hygiene), product planning, marketing and launch, App Store work, design and UX
audits, SEO, agent fleets and machine setup. Each skill is a `SKILL.md` with
optional Markdown references, subagent prompts, and, for some, helper scripts
under `scripts/`. Suite children sit one level down
(`diagram-generator/drawio-generator/`).

Source: [github.com/luongnv89/skills](https://github.com/luongnv89/skills) ·
Homepage: [luongnv.com/skills](https://luongnv.com/skills/) · License: MIT

## Install

```bash
# agent-skill-manager: one TUI/CLI across agents
npm install -g agent-skill-manager
asm install github:luongnv89/skills

# or the skills CLI: one skill, several, or all of them
npx skills@1.7.0 add https://github.com/luongnv89/skills --skill code-review
npx skills@1.7.0 add https://github.com/luongnv89/skills
```

`install.sh` (from a clone) and `remote-install.sh` (no clone) install the same
folders. Claude loads a skill on its own when your request matches its
description, or you call it as `/<skill>`, for example `/code-review`.

## Before you run a skill

- **Some skills act as you.** They run your own `git`, `gh`, `twine` and
  `npm`, signed in however you set them up; no skill reads a sign-in itself.
  `cut-release` commits, tags, pushes, creates a GitHub release
  and publishes to PyPI and npm **without asking by default**; pass `--no-auto`
  to confirm each step. `auto-push` stages everything, commits and pushes once
  its sensitive-file and large-file scan passes. `idea-validator` commits and pushes its reports to your ideas repo without a further prompt. `github-pages-publish` pushes the site to the target repo's default branch and sets its Pages source without a further prompt, but asks before creating a repo or making one public. Other skills that push, delete branches or open PRs ask first.
- **Agent-fleet skills pass on autonomy.** `herdr-agent`, `hc-agent` and `rex-agent` start
  worker agents with the same permission-bypass flags as the agent that
  launched them (`--dangerously-skip-permissions`, `bypassPermissions`, Codex
  bypass, pi `--approve`). They print a warning, and `--without bypass` turns
  this off. `issue-work-loop` drops those flags, then switches Claude workers
  to auto-accept edits and OpenCode workers to the full-permission Build agent.
  None of these skills edits your Claude settings files.
- **Some skills install software.** `test-coverage` installs missing
  coverage tools, and `cli-builder` adds CLI framework dependencies to the
  project it builds. `dev-machine-setup`, `security-setup`, `ollama-optimizer`
  and `user-test` install only after you approve each item: `dev-machine-setup` can run remote installers (Homebrew, NodeSource, uv, Oh
  My Zsh, starship, Claude Code) and system package managers with `sudo`.
  `security-setup` and `ollama-optimizer` install tools they need. `user-test`
  installs a project's dependencies only from its lockfile and Playwright only
  into its own run folder.
- **Data leaves your machine only where the table below says.** Model-provider
  traffic depends on your own Claude Code setup and is not listed. Third-party
  services have their own terms; this catalog makes no promise about how they handle
  data. `opencode-runner` sends the task to OpenCode's free cloud models, which
  may use it for training.
- Some skills need external tools or other skills: authenticated `gh`,
  OpenCode, Herdr, Rex, gstack `browse`, the idd skills and `asm`. No skill
  bundles them. See each skill's `SKILL.md` for its prerequisites.

## What each skill runs, sends or fetches

"Your git remote" means `git fetch`/`pull` against the repository you are
working in. That is the only network access many skills make.

| Skill | Network destinations | Data sent | Actions taken as you | Tools it runs |
|---|---|---|---|---|
| agent-config | your git remote | none | none; writes local files only | git |
| agent-profile | your git remote (repo sync before a run in a git repo); the harness CLI you pick contacts its own model provider | the task prompt and the repository files the delegated agent reads, sent by that harness to its provider | runs the harness under your own login only after you say go to the command it shows; a `full` permissions run needs a separate yes every time; creates a git worktree and branch only if you choose one; never commits, merges or pushes | python3, git, mcc (optional), the harness CLI: claude, pi, opencode, codex, droid, devin, grok or gemini |
| agent-text-audit | your git remote (sync before a run that edits); in the ablation, the headless agent CLI you approve contacts its own model provider | none without the ablation; in it, the task prompts and the repository files the agent runs and the judge read, sent by that CLI to its provider | after its confirmations: local commits on a `chore/agent-text-audit-<date>` branch, and agent runs under your own login in copies of the repo in a work directory outside it (by default under `~/.cache/agent-text-audit/`); never pushes without a yes | git, python3; a headless agent CLI such as `claude -p` for the ablation |
| ai-job-scout | web search and fetch: public profiles, employer career sites, ATS boards (Greenhouse, Lever, Ashby, Workable), job aggregators | search queries built from the candidate's skills, roles and location | none; never applies or contacts anyone | web search/fetch, optional browser |
| appstore-assets | your git remote; developer.apple.com (screenshot and creative-asset spec pages); Google Fonts and raw.githubusercontent.com/google/fonts (caption font and its license); the app's landing page when there is no code; GitHub when `asm deps acquire` fetches `emil-design-eng` | the spec and font URLs, the font family name, the landing-page URL | none; never commits, pushes or uploads to App Store Connect | git, python3 (Pillow), headless Chrome/Chromium, asm, web fetch/browse |
| appstore-review-checker | your git remote | none | none; never reads App Store Connect keys | git |
| aso-marketing | your git remote | none | none; store uploads are left to you | git |
| auto-push | your git remote | all working-tree changes and the commit message | `git add`, commit and push, automatic once the safety scan passes | git |
| automation-ready | your git remote; plus whatever each skill you select lists in its own row | none from this skill; the selected skills' own rows apply | after you reply to its menu: pulls the starting branch once, creates a local `chore/automation-ready-<date>` run branch, and runs the skills you picked, each asking for its own approvals; with `commit`, one local commit per step; no push | git, asm (optional); the selected skills' own tools |
| bloodshot-video | github.com (one clone of anomalyco/bloodshot at a pinned commit, plus its compiler release, only after you say yes) | none | none; writes only in the project folder and its engine cache (`~/.cache/bloodshot-video`); runs the engine's prebuilt compiler and the films it builds; never posts, commits or uploads | python3, git, clang, ffmpeg, ffprobe, magick, the Bloodshot engine, `screencapture` and `xcrun simctl` for captures |
| brand-name-checker | web search/fetch: npm, PyPI, Homebrew, Debian/Ubuntu packages, social sites, domain registrars, WIPO, EUIPO, INPI | the candidate name | none | web search/fetch, git |
| cleanup-project | your git remote, GitHub API via `gh` | branch names; on confirmation, commits, branches and PR text | after one confirmation: delete remote branches, push main or archive branches, `gh pr create` | git, gh |
| cli-builder | your git remote; package registries when adding CLI framework dependencies | dependency names | local branch and commits only | git, pip, npm, go, `npx oclif`, project test runner |
| code-analysis-setup | your git remote; pre-commit hook repos and package registries, only for tools you approve; the generated CI fetches GitHub Actions, the tools, and advisory databases (OSV.dev, Semgrep registry rules if planned) when it runs | none from the skill; the generated dependency scans send package names and versions to the advisory service | after you approve the plan: appends hook entries, writes a CI workflow and baseline files, installs the approved tools and hooks, runs the hook once to time it; no commit or push | git, pre-commit, husky or lefthook, and the analyzers you approve (ruff, eslint, gitleaks, semgrep, osv-scanner and similar) |
| code-review | your git remote; Context7 MCP (optional) | library doc queries | local commits per cleanup category (cleanup mode); no push | git, knip, madge, ts-prune, vulture, jscpd, pylint and similar linters |
| codebase-modernizer | package registries and advisory databases (npm, PyPI, Go proxy and vuln DB, crates.io and RustSec, RubyGems, Maven, Packagist, NuGet, pub.dev, Hex) unless `--offline`; Context7 (optional); your git remote | dependency names, versions and lockfile trees | none; read-only, never installs or upgrades | `dep_scan.sh` with npm, pip-audit, govulncheck, cargo audit and similar; local `tsc` |
| codebase-optimizer | your git remote (sync before the baseline); GitHub via `gh` for linked issue text (optional); your package registry only for a dev dependency or verifier you approve at the gate | issue numbers to `gh`; package names to the registry | after your approval at the gate: creates the `optimize/<date>` branch and commits to it (new tests, benchmark harness, `verification/` files, removals of dead code and unused dependencies); never pushes, force-pushes, rewrites history, or edits or skips existing tests | git, python3, your project's own test, build and benchmark commands, and profilers or verifiers already installed (for example hyperfine, py-spy, pprof, TLC, Dafny, Kani, Z3); `gh` (optional) |
| comment-audit | GitHub API via `gh`, only for issues you approve; your git remote | issue titles and bodies, which quote the removed comments and their file paths | after you approve each plan: writes ADRs, files issues, deletes comments, adds a lint ratchet, and commits locally; no push | git, gh, the project's linter and test runner |
| cut-release | your git remote, GitHub API via `gh`, PyPI (`pypi.org` JSON API, `twine upload`), npm registry | release commits, tags, release notes, built packages, package lookups | **automatic by default**: commit, tag, push, `gh release create`, `twine upload`, `npm publish`; `--no-auto` asks first; never force-pushes. A registry that refuses the upload is skipped and reported | git, gh, curl, python -m build, twine, npm, your project's build |
| design-optimizer | the target URL and its robots.txt, sitemap.xml and llms.txt; headless browser via `browse`; isitagentready.com only through `website-agent-readiness` after you approve | HTTP requests for the public pages; the target URL | git fetch/pull in apply mode; no push | curl, python3, asm, git, delegated review skills |
| dev-machine-setup | OS package repositories, npm registry, raw.githubusercontent.com, deb.nodesource.com, astral.sh, starship.rs, github.com plugin clones, claude.ai/install.sh | package and download requests only | each item needs your yes: `sudo` installs, `curl \| sh` and `irm \| iex` installers, `npm install -g`, `chsh`, shell rc edits (with backup), global git config, Windows app removal | brew, apt, dnf, pacman, winget, npm, curl, git, PowerShell |
| devops-pipeline | your git remote; generated hooks and CI fetch pre-commit hook repos, npm packages, and GitHub Actions when they run | none; the generated CI writes coverage to the job summary on GitHub | writes pre-commit and CI config, installs git hooks; no commit or push | git, pre-commit; generated hooks run prettier, eslint, tsc |
| diagram-generator | none | none | none | asm; routes to drawio-generator or excalidraw-generator |
| doc-manager | your git remote; your own health endpoint when the generated check script runs | a GET to your endpoint | creates a feature branch and writes docs; no commit unless asked | git, bash, mmdc (optional) |
| dont-make-me-think | the target URL via `browse` (live-URL path only); your git remote (redesign mode) | page loads; screenshots are processed locally | UI edits after you confirm the diff; no commit | browse, asm, python3 (Pillow, OpenCV), git |
| drawio-generator | your git remote, before writing into a repo | none | none | git |
| excalidraw-generator | your git remote, before writing into a repo | none | none | git |
| frontend-design | your git remote; optional browser for render checks | none | writes UI files after approval; runs your build, lint and test commands | git, project tooling |
| github-pages-publish | your git remote; GitHub via `gh` (the target repo, its Pages settings and Actions runs, release lookups for the `actions/*` deploy actions); the published site (live check) | the site content you publish, which becomes a public website | commits and pushes the site to the target repo's default branch and sets Pages to deploy from Actions without a further prompt; asks before creating a repo or making a private repo public | git, gh, python3, asm (optional, for frontend-design) |
| hc-agent | the local Herdr desktop app via `hc` and `herdr-app`; workers contact their own model providers | task prompts typed to worker agents | starts workers with the launcher's permission-bypass flags by default (see above); types into worker terminals; closes worker panes only after confirmation | hc, herdr-app, python3, claude, codex, pi |
| herdr-agent | local Herdr socket; workers contact their own model providers | task prompts typed to worker agents | starts workers with the launcher's permission-bypass flags by default (see above); types into panes | herdr, python3, claude, codex, pi |
| idea-validator | web search; your ideas repo remote | idea text and search queries; reports committed to your remote | commits and pushes `idea.md` and `validate.md` without a further prompt | git, web search |
| install-script-generator | your git remote; a HEAD request to raw.githubusercontent.com when `install.sh` already exists | repository owner, name and branch | none; no commit or push | git, python3 helpers (dry run), bash, shellcheck, curl |
| issue-resolver-all | GitHub API via `gh`, your git remote, worker agents' model providers | issue and PR data, repository source and diffs to workers; commits and merges on your default branch | workers open PRs and **merge them into the default branch**: auto-pilot's balanced merges, plus PRs left open only for CI status or a sensitive change once local tests pass (`--strict` turns that off); asks once before the first worker starts; clones the repo into `../<repo>-sessions/`; workers start with the launcher's permission-bypass flags (see above) | gh, git, rex, python3, asm, idd skills |
| issue-work-loop | GitHub API via `gh`, your git remote, worker agents' model providers | issue and PR data, repository source and diffs to workers; commits to the PR branch | workers commit and push (never force) to the PR branch; ISSUE mode opens a PR; never merges | gh, git, herdr (TUI) or hc and herdr-app (desktop app), asm, idd skills |
| landing-page-generator | your git remote; the built pages may load web fonts or a pinned Mermaid script in your browser | none | none unless you ask for a commit | git, python3, asm (optional, for frontend-design) |
| logo-designer | your git remote; the generated showcase page loads Google Fonts in your browser | none | none | git, `open`, the first PNG rasterizer found: rsvg-convert, magick (ImageMagick), inkscape or headless Chrome |
| marketing-video | the product pages or repo you give (read-only); Microsoft's free Edge read-aloud service through edge-tts for the voice | the voice-over lines, to the edge-tts service | none; never posts, uploads, schedules or logs in anywhere; writes files only in the project folder | python3, ffmpeg, ffprobe, headless Chrome or Chromium, uv (optional, to run edge-tts) |
| ollama-optimizer | your local Ollama server; the Ollama model registry on `ollama pull` (after approval) | a benchmark prompt to local Ollama; model names to the registry | each change needs approval: shell rc edits, `launchctl setenv`, `sudo` systemd drop-ins, service restarts | ollama, nvidia-smi, rocm-smi, launchctl, systemctl, sudo |
| opencode-runner | OpenCode Zen (opencode.ai) and its free-model providers; your git remote | the task prompt, files passed with `--file`, and repository files OpenCode reads. Free models may use this data for training | OpenCode may edit files in the working directory; the skill does not commit | opencode, git |
| oss-ready | GitHub API via `gh repo view`; your git remote | the repository name (read-only) | creates a local branch; no commit or push | git, gh, python3 |
| prd-generator | your ideas repo remote | `prd.md` and `README.md` commits | commit and push after asking; never force | git |
| product-launch | the landing page you give; the public submit, pricing and rules pages of shortlisted launch sites (read-only); GitHub API via `gh` only for an opted-in metadata edit; your git remote | the landing-page URL; repo description, homepage and topics only if you confirm the `gh repo edit` command | `gh repo edit` after two confirmations; never signs up, submits, votes, pays or posts on any launch site; never commits | curl, python3, gh (optional), asm (optional), git |
| product-planner | your git remote; member skills reach their own destinations | none itself | none itself; `idea-validator` pushes without asking, the other members ask first | git, asm, planning skills |
| readme-generator | your git remote | none | writes `README.md` and a backup of the old one; no commit unless asked | git |
| rex-agent | local Rex server socket; workers contact their own model providers | task prompts typed to worker agents | starts workers with the launcher's permission-bypass flags by default (see above); types into worker blocks; closes blocks only after confirmation | rex, python3, claude, codex, pi, gemini |
| search-optimizer | the target site's page, robots.txt, sitemap.xml and llms.txt; isitagentready.com only through `website-agent-readiness` after you approve; your git remote | the target URL | git fetch/pull; no push | curl, python3, git, asm, delegated audit skills |
| security-setup | package registries for approved tool installs; Trivy vulnerability DB download; your git remote. Installed hooks then run offline | package names only | writes hook config, scripts and `SECURITY.md` after a dry run and approval; no push | git, pre-commit, gitleaks, trivy, semgrep, bandit, detect-secrets |
| seo-ai-optimizer | web search for current guidance; your deployed site when needed; isitagentready.com only through `website-agent-readiness` after you approve; your git remote | generic search queries, the URL you supply | edits SEO files after plan approval and per-diff confirmation; no push | python3, git, asm |
| simulation-showcase | your git remote; whatever your own product contacts when the skill runs it for the capture; the built pages may load web fonts in your browser | none from the skill itself | runs and installs your product in a throwaway folder; asks before a run that needs a real account, costs money or changes anything outside that folder; no commit or push | git, python3, node, headless Chrome or Chromium, asm (optional, for frontend-design), your product |
| tad-generator | web search/fetch for technology research; your git remote | stack research queries; `tad.md` commits | commit, then push only after you approve | git, mmdc (optional) |
| tasks-generator | your git remote | `tasks.md` commits | commit, then push only after you approve | git, python3 |
| test-coverage | npm registry if `npx jest`/`npx vitest` is not installed locally; package registries for coverage tools (pytest-cov, nyc, cargo-tarpaulin); your git remote | package names | creates a feature branch and commits new tests locally; installs missing coverage dev dependencies; no push | your test runner, git |
| tmux-agent-comms | none itself; agent CLIs it launches use their own network | task text typed into local sessions | asks before ending or killing sessions | tmux, python3, bash |
| user-test | your git remote; the app under test (localhost, or the URL you give); npm registry when it installs Playwright into its run dir; Ubuntu or npm mirrors only if you approve browser system packages | test inputs typed into the app, named `ut-<run>` | none by default: fixes stay uncommitted; asks before any payment, email or post to real people; commits only on request; never pushes | your app's start, build and test commands, python3, git, curl, Playwright or browser tools, tmux, `docker compose up/stop` for services it starts |
| ux-ax-review | the target site's pages, robots.txt, sitemap, llms.txt and public machine-readable routes; your git remote | the target URL and paths it reads | none; no commit, form submission or publishing | browser/retrieval tools, git, python3 |
| verify-setup | your git remote; the package registries your project's own install command uses, only for an install you approve | none beyond your project's own install | after you approve the plan: writes `.claude/skills/verify/`, `.agents/skills/verify/`, a feature map and `.verify/`, runs your app's own commands three times, optionally adds one line to AGENTS.md; no commit or push | git, curl, your project's runtime and package manager; a browser tool only if already installed or you approve its install |
| viral-product-evaluator | the landing-page URL via `browse`, after you confirm; competitor pricing research; your git remote | the landing-page URL | writes `viral-evaluation.md` only | browse, asm, git, python3 |
| website-agent-readiness | isitagentready.com (`POST /api/scan`, after approval gate G1; localhost is refused); GitHub API via `gh` | the target URL, which isitagentready.com then fetches; plan tasks become GitHub issues | creates a GitHub epic and issues through `plan-to-issues` after gate G4 | curl, python3, git, gh, asm |

## Support

Report problems at
[github.com/luongnv89/skills/issues](https://github.com/luongnv89/skills/issues).
The full catalog, other install methods and contribution guide are in the
[repository README](https://github.com/luongnv89/skills#readme).
