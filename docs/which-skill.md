# Which skill, when

You don't need to know the skill names. Describe your situation with three questions, pick the moves you need, and run one skill per move.

To have an agent do this with you, ask `find-me-skills`: "this repo is a mess, what do I run first?" It looks at the repo and checks which skills you have. Install it with `asm install github:luongnv89/asm:skills/find-me-skills`.

## 1. Describe your situation

- **Where is the project?** Only an idea, being built, live, neglected, inherited, about to change hands.
- **What should be different afterwards?** A decision, less mess, a feature, more speed, a release, more users.
- **What limits you?** Time, tokens, being away, nothing may change, other people in the repo.

## 2. Pick your moves

Most situations need two to four moves. Keep the order: each move makes the next one safer.

| Move | When you think | Skills to start from |
|---|---|---|
| **Understand** | "I don't know what state this is in" | `codebase-modernizer` for the whole repo · `code-review mode:slop` for AI clutter · `user-test` ("report only") for the running app · `design-optimizer` for UI and UX · `diagram-generator` to draw it |
| **Decide** | "What should I do? Is it worth it?" | `idea-validator` · `product-planner` for idea to tasks · `viral-product-evaluator` for growth · `brand-name-checker` · `issue-triage`† · `plan-to-issues`† |
| **Clear** | "Too much junk in the way" | `cleanup-project` for git and issues · `code-review mode:cleanup` for code · `comment-audit` · `test-coverage` ("purge the useless tests") · `agent-text-audit` for agent instructions |
| **Protect** | "If I break something, will I notice?" | `test-coverage` · `devops-pipeline` for hooks and CI · `security-setup` · `verify-setup` for an end-to-end check · `automation-ready` to set up several at once |
| **Change** | "Build it, fix it, make it faster" | `issue-resolver`† for one issue · `auto-pilot`† or `issue-resolver-all` for the backlog · `frontend-design` · `cli-builder` · `codebase-optimizer` for speed and size |
| **Prove** | "Can people rely on it?" | `code-review` · `user-test` · `issue-pr-review`† · `appstore-review-checker` |
| **Explain** | "Would a newcomer understand it?" | `readme-generator` · `doc-manager` · `oss-ready` · `logo-designer` · `landing-page-generator` or `simulation-showcase` |
| **Ship** | "Get it out" | `auto-push` for daily work · `cut-release` · `install-script-generator` · `github-pages-publish` · `appstore-assets` |
| **Reach** | "It works, but nobody knows" | `search-optimizer` · `aso-marketing` · `product-launch` · `marketing-video` |
| **Equip**, any time | "My machine or my agents slow me down" | `dev-machine-setup` · `automation-ready` ("audit my agent history") · `agent-profile` · `opencode-runner` for free models |

† Comes from [luongnv89/idd](https://github.com/luongnv89/idd), not this catalog. It works on GitHub issues and needs `gh`, as does `issue-resolver-all`.

## 3. Cut it to your limits

| Your limit | Do this |
|---|---|
| Nothing may change | Stay in Understand and Decide. `codebase-modernizer` and `code-review mode:slop` only write reports |
| 15 minutes | Do the one move that unblocks the rest |
| Many tokens, and you'll be away | Use skills that ask nothing, or once at the start: `codebase-modernizer`, `code-review mode:slop`, `user-test`, `codebase-optimizer`, `auto-pilot`† |
| Few tokens | Run one skill on one folder or diff, not on the whole codebase |
| Other people in the repo | Use skills that end in a pull request. Avoid those that merge or delete branches |

## Examples

These show how to combine moves. Yours can be different.

| Situation | Path |
|---|---|
| Beginning of a project | `product-planner` → `plan-to-issues`† → `issue-resolver`† → `automation-ready` once code runs |
| Middle of a mess | `cleanup-project` → `codebase-modernizer` → `plan-to-issues`† → `issue-resolver`† |
| Back after six months | `codebase-modernizer` → `test-coverage` → `issue-resolver`† |
| Many tokens to burn | Open issues: `auto-pilot`†. Good tests: `codebase-optimizer`. Neither: `codebase-modernizer` |
| First public release | `security-setup` → `brand-name-checker` → `user-test` → `oss-ready` → `readme-generator` → `landing-page-generator` → `cut-release --no-auto` → `product-launch` |
| New version | `code-review` → `user-test` → `test-coverage` → `cut-release` |
| Bug in production | `issue-resolver`† → `user-test` on that flow → `cut-release patch` |
| Demo tomorrow | `user-test` on the demo flow only, then stop changing things |
| Better quality everywhere | `user-test` → `test-coverage` → `design-optimizer` → `codebase-optimizer` → `security-setup` |
| Looking for new ideas | `user-test` ("report only") → `viral-product-evaluator` → [ask for ideas](#ask-for-ideas) → `idea-validator` |
| It works, nobody uses it | `user-test` ("report only") → `viral-product-evaluator` → `search-optimizer` → `product-launch` |
| Handing it over | `cleanup-project` → `verify-setup` → `doc-manager` |
| Agents keep making mistakes here | `automation-ready` ("audit my agent history") → `agent-text-audit` → `verify-setup` |
| CI is slow or expensive | `devops-pipeline` → `test-coverage` ("purge the slow tests") |
| Submitting an iOS or macOS app | `user-test` → `aso-marketing` → `appstore-assets` → `appstore-review-checker` |

## Before you run

- **`auto-pilot`† merges pull requests without asking.** `issue-resolver-all` merges after one approval, by default even when CI is not green; `--require-ci --hold-sensitive` is stricter. Both have `--dry-run`.
- **`cut-release` publishes without asking**, unless you add `--no-auto`.
- **`codebase-optimizer` and `code-review mode:cleanup` rewrite code.** Without working tests, nothing shows what they broke. `codebase-optimizer` also waits for one approval, so answer it before you leave.
- **Before a repo goes public, scan its history** with `gitleaks git` and rotate any secret found. `security-setup` only protects new commits.
- `design-optimizer` already runs `dont-make-me-think` and `ux-ax-review`. Don't run those separately.

## Ask for ideas

No skill here invents features. After the two reports, ask your agent:

> Read the README, the code, the open issues, viral-evaluation.md and the user-test report. Propose 10 additions users would notice. For each: who needs it, evidence from what you read, effort (S/M/L), and what we could remove instead. Rank by value for effort, and recommend one.
