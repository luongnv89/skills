# Handoff

What to tell each skill when its step starts. Send the request as if the user had typed it, then add each context line that applies. The skill then runs its own workflow: its questions, approvals, writes and final report.

## Requests

| Layer | Status | Request |
|---|---|---|
| 1 | `missing`, `partial` | "Set up pre-commit hooks and GitHub Actions quality gates for this repo." |
| 1 | `partial` with `other_ci` only | "Set up pre-commit hooks for this repo. Its CI is <file>, which stays unchanged." |
| 1 | `ready` | "Audit this repo's pre-commit hooks and GitHub Actions, and propose fixes." |
| 2 | `missing`, `partial` | "Plan static analysis for this repo, merged into its existing hooks and CI. It has no <each category the survey marked no>." |
| 2 | `ready` | "Review this repo's static analysis and plan only what is missing or slow." |
| 3 | `missing` | "Set up a verify skill for this repo." |
| 3 | `stale`, `ready` | "Update this repo's verify skill and feature map to match the current app, then stress-test it." |
| 4 | `missing` | "Create AGENTS.md for this repo. Show me the draft and wait for my approval before writing." |
| 4 | `partial`, `stale`, `ready` | "Update AGENTS.md for this repo with a full pass. Show me the diff and wait for my approval before writing." |
| 5 | any | "Improve test coverage for this repo: find untested branches and edge cases, and add tests." |
| 6 | `missing`, `partial` | "Make this repo open-source ready: add the community files it lacks. It has no <each value the survey marked none>." |
| 6 | `ready` | "Check this repo's open-source community files and add only what is missing." |
| 7 | `missing` | "Set up IDD for this repo: generate its .idd.yml." |
| 7 | `partial` with a `legacy_config` | "Set up IDD for this repo. It has a legacy .gitissue.yml and no .idd.yml." |
| 7 | `partial` otherwise, `ready` | "Refresh this repo's .idd.yml against its current stack." |

Never word layer 4's request as "review", "audit" or "check": `agent-config` reads those words as its read-only audit and writes nothing. Never ask it for a CLAUDE.md. It writes `AGENTS.md` and migrates each CLAUDE file in the repo to import it.

## Context lines

Add each line whose condition holds:

| Condition | Line |
|---|---|
| Every step | "automation-ready <synced <start branch> at <sha> \| skipped its sync (<reason>)>, then created this local branch <run branch> for this task. It has no copy on origin, and the user's reply to the automation-ready menu approved skipping your whole Repo Sync block, stash included. Record your sync as skipped for that reason." |
| `commit` is off | "The user turned commits off for this run: commit nothing, and leave every file you write uncommitted. automation-ready drafts the commits in its final report." |
| `commit` is off and earlier steps left files | "Earlier steps in this run changed these files and left them uncommitted: <list>. They are on your pre-sync list; follow your own rules for them." |
| Layer 1 or 2, and the survey's `hook_manager` is `husky` or `lefthook` | "This repo's hook manager is <manager>. Keep it and add hooks there; do not install a second hook manager." |
| Layer 4, after layers 1–3 ran | "Earlier steps in this run added: <hook config, workflows, analyzers, verify skill paths>. Make sure AGENTS.md lists the commands they introduced." |
| Layer 5 | "Keep the current branch <run branch>: automation-ready created it for this task." |
| Layer 6 | "Keep the current branch <run branch>: automation-ready created it for this task, and the user's reply to its menu approved working there. In your Step 0, read the current and default branch (items 1 and 2), then create or switch to no branch." |
| Layer 5, and `dirty` was above 0 before the run | "These files held the user's uncommitted work before the run: <list>. Some may be staged: your commit must hold only files you wrote. Leave uncommitted any test that depends on their uncommitted changes, and list it." |

Never pass `--auto` or set `IDD_AUTO_MODE` for layer 7, and never choose between `init-idd`'s overwrite, merge and cancel: with an existing config it asks the user.

Never add a line that approves a plan, a diff, a merge or an install. Those approvals come from the user's reply to the skill's own question.

## What each skill does on its own

Read this to set the user's expectations in the menu and the step report. It does not change what the skill does.

| Skill | Asks the user before | Commits | Stops when |
|---|---|---|---|
| `devops-pipeline` | merging into an existing file; removing a foreign hook. New files are written without a question | nothing; it stages the files it wrote and keeps `<file>.bak` until the user confirms | `pre-commit` is not installed (it prints the install command) |
| `code-analysis-setup` | anything: its plan is approved by item ID | nothing | the plan is rejected |
| `verify-setup` | anything: its plan is approved by item ID | nothing | the repo has nothing to boot or run |
| `agent-config` | writing: it shows the draft or diff | nothing | the user declines the diff |
| `test-coverage` | committing a test that exposed a suspected bug | its new tests on the run branch, when `commit` is on | existing tests fail (`BLOCKED`) |
| `oss-ready` | writing: it asks for the security and conduct contacts, and confirms before adding community files when `gh` reports the repo private. A file that exists only gets missing sections added | nothing | its Step 1 fails (`BLOCKED`) |
| `init-idd` | replacing a config that exists: overwrite, merge or cancel. A missing `.idd.yml` is written without a question | nothing | an existing config does not parse (`BLOCKED`), or the user cancels |
