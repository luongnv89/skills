# Survey

Step 1 and Step 5 run the same read-only survey. It reads files and git metadata only: no fetch, stash, install, hook run or repo command. The checks are shallow on purpose. Each skill runs its own full detection when its step starts.

## Survey block

Fill in `here`, then run the block once. It prints `key=value` lines.

```bash
here="<the directory holding this SKILL.md>"
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" || exit 1
echo "root=$PWD"
if git rev-parse --git-dir >/dev/null 2>&1; then
  echo "git=yes branch=$(git symbolic-ref --quiet --short HEAD || echo DETACHED) head=$(git rev-parse --short HEAD 2>/dev/null || echo none)"
  def=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null); def=${def#origin/}
  [ -z "$def" ] && for b in main master; do git show-ref --verify --quiet "refs/heads/$b" && { def=$b; break; }; done
  git remote get-url origin >/dev/null 2>&1 && o=yes || o=no
  echo "default=${def:-unknown} origin=$o upstream=$(git rev-parse --abbrev-ref '@{u}' 2>/dev/null || echo none) behind=$(git rev-list --count 'HEAD..@{u}' 2>/dev/null || echo n/a)"
  gd=$(git rev-parse --git-dir); busy=no
  for m in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do [ -e "$gd/$m" ] && busy=yes; done
  echo "dirty=$(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') in_progress=$busy"
  files=$(git ls-files -co --exclude-standard)
else
  echo "git=no"
  files=$(find . -type f -not -path './.git/*' -not -path '*/node_modules/*' | sed 's#^\./##')
fi
pick() { r=$(printf '%s\n' "$files" | grep -E "$1" | head -4 | tr '\n' ' '); r=${r% }; echo "${r:-none}"; }
since() {
  last=$(git log -1 --format=%H -- "$@" 2>/dev/null)
  if [ -z "$last" ]; then echo "uncommitted"; return; fi
  echo "commits_since=$(git rev-list --count "$last..HEAD") cmd_changes=$(git rev-list --count "$last..HEAD" -- .github/workflows Makefile justfile Taskfile.yml .pre-commit-config.yaml lefthook.yml .husky)"
}
hp=$(git rev-parse --git-path hooks 2>/dev/null); on=no; [ -n "$hp" ] && [ -f "$hp/pre-commit" ] && on=yes
mgr=none; [ -f .pre-commit-config.yaml ] && mgr=pre-commit; { [ -f lefthook.yml ] || [ -f .lefthook.yml ]; } && mgr=lefthook; [ -d .husky ] && mgr=husky
echo "L1 hook_manager=$mgr hook_config=$(pick '^(\.pre-commit-config\.ya?ml|\.?lefthook\.ya?ml|\.husky/[^_/][^/]*)$') installed=$on github_ci=$(pick '^\.github/workflows/[^/]+\.ya?ml$') other_ci=$(pick '^(\.gitlab-ci\.yml|\.circleci/config\.yml|Jenkinsfile|azure-pipelines\.yml|bitbucket-pipelines\.yml|\.travis\.yml)$')"
txt=$(printf '%s\n' "$files" | grep -E '^(\.pre-commit-config\.ya?ml|\.?lefthook\.ya?ml|\.husky/[^_/][^/]*|package\.json|pyproject\.toml|setup\.cfg|tox\.ini|Makefile|justfile|Cargo\.toml|\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci\.yml|security/security-tools\.json)$' |
  while IFS= read -r f; do [ -f "$f" ] && cat -- "$f"; done)
has() { if printf '%s\n' "$files" | grep -Eq "$2" || printf '%s\n' "$txt" | grep -Eiq "$3"; then printf '%s=yes ' "$1"; else printf '%s=no ' "$1"; fi; }
l2="$(has lint '(^|/)(eslint\.config\.[cm]?[jt]s|\.eslintrc[^/]*|biome\.jsonc?|\.oxlintrc\.json|\.?ruff\.toml|\.flake8|\.pylintrc|\.golangci\.ya?ml|\.rubocop\.yml|\.swiftlint\.yml|clippy\.toml)$' 'eslint|biome|oxlint|ruff|flake8|pylint|golangci|clippy|rubocop|swiftlint|ktlint|detekt|shellcheck')$(has sast '(^|/)(\.semgrep\.ya?ml|\.semgrep/.+|\.bandit)$' 'semgrep|codeql|bandit|gosec|brakeman|njsscan')$(has secrets '(^|/)(\.gitleaks\.toml|\.secrets\.baseline)$' 'gitleaks|detect-secrets|trufflehog|ggshield')$(has deps '^(\.github/dependabot\.ya?ml|\.github/renovate\.json5?|renovate\.json5?|\.renovaterc(\.json)?)$' 'osv-scanner|pip-audit|npm audit|pnpm audit|yarn audit|govulncheck|cargo[- ]audit|cargo[- ]deny|trivy|dependency-review-action|"renovate"')"; echo "L2 ${l2% }"
v=$(pick '^\.(claude|agents)/skills/verify[^/]*/SKILL\.md$')
app=$(files=$(printf '%s\n' "$files" | grep -Ev '(^|/)(examples?|[a-z-]*fixtures?|testdata|tests?|__tests__|spec|vendor|third_party|docs?)/'); pick '(^|/)(Dockerfile|docker-compose\.ya?ml|compose\.ya?ml|Procfile|manage\.py|__main__\.py|main\.go|main\.rs|app\.py|server\.[cm]?[jt]s)$|^((public|src)/)?index\.html$|^(src/)?(main\.py|(app|index|main|server)\.[cm]?[jt]s)$|^cmd/')
grep -Eqs '"(bin|start|dev|serve)"[[:space:]]*:' package.json && app="$app package.json:bin/start/dev"
grep -Eqs '^\[(project\.scripts|tool\.poetry\.scripts)\]|console_scripts' pyproject.toml setup.cfg setup.py && app="$app python:scripts"
grep -Eqs '^\[\[bin\]\]' Cargo.toml && app="$app Cargo.toml:bin"
d3=n/a; [ "$v" != none ] && d3=$(since $(printf '%s\n' "$v" | tr ' ' '\n' | while IFS= read -r p; do dirname "$p"; done))
echo "L3 verify_skill=$v app_signals=${app#none } drift=$d3"
a=none; [ -f AGENTS.md ] && a="AGENTS.md:$(wc -l < AGENTS.md | tr -d ' ')_lines"
c=""; for f in CLAUDE.md .claude/CLAUDE.md; do
  [ -e "$f" ] || continue
  if { [ -L "$f" ] && readlink "$f" | grep -q 'AGENTS\.md$'; } || grep -Eq '^@(\.\.?/)*AGENTS\.md' "$f"; then c="$c $f:imports"; else c="$c $f:no-import"; fi
done
d4=n/a; [ -f AGENTS.md ] && d4=$(since AGENTS.md)
c=${c# }; echo "L4 agents_md=$a claude_files=${c:-none} drift=$d4"
mono=no; { [ -f pnpm-workspace.yaml ] || [ -f go.work ] || [ -f lerna.json ] || [ -f nx.json ] || [ -f turbo.json ] || grep -qs '"workspaces"' package.json || grep -qs '^\[workspace\]' Cargo.toml; } && mono=yes
echo "monorepo=$mono"
m=""; for f in package.json pyproject.toml go.mod Cargo.toml; do [ -f "$f" ] && m="$m $f"; done
n=$(printf '%s\n' "$files" | grep -Ec '(^|/)(tests?|__tests__|spec)/.+\.(py|[cm]?[jt]sx?|go|rs)$|[._-](test|spec)\.[cm]?[jt]sx?$|(^|/)test_[^/]+\.py$|_test\.(py|go)$')
[ -f Cargo.toml ] && grep -rqs '#\[cfg(test)\]' src && n=$((n + 1))
cov=none
for r in coverage/coverage-summary.json coverage/lcov.info lcov.info coverage.xml coverage/cobertura-coverage.xml coverage.out cover.out .coverage; do
  [ -f "$r" ] || continue
  case "$r" in
    *summary.json) p=$(tr -d ' \n' < "$r" | sed -n 's/.*"total":{"lines":{[^}]*"pct":\([0-9.]*\).*/\1/p') ;;
    *lcov.info) p=$(awk -F: '/^LF:/{f+=$2} /^LH:/{h+=$2} END{if(f) printf "%.1f", 100*h/f}' "$r") ;;
    *.xml) p=$(grep -o 'line-rate="[0-9.]*"' "$r" | head -1 | grep -o '[0-9.][0-9.]*' | awk '{printf "%.1f", $1*100}') ;;
    *.out) p=$(awk 'NR>1{s+=$2; if($3>0) c+=$2} END{if(s) printf "%.1f", 100*c/s}' "$r") ;;
    *) p="" ;;
  esac
  cov="$r:${p:-unparsed}"; break
done
t=$(grep -Ehs '^[[:space:]]*fail_under[[:space:]]*=' pyproject.toml setup.cfg .coveragerc tox.ini | head -1 | sed 's/[^0-9.]//g')
m=${m# }; echo "L5 manifests=${m:-none} test_files=$n coverage=$cov threshold=${t:-80}"
one() { r=$(printf '%s\n' "$files" | grep -Ei "$1" | head -1); echo "${r:-none}"; }
echo "L6 license=$(one '^(\.github/|docs/)?(licen[sc]e|copying)(\.[a-z]+)?$') readme=$(one '^(\.github/|docs/)?readme(\.[a-z]+)?$') contributing=$(one '^(\.github/|docs/)?contributing(\.[a-z]+)?$') conduct=$(one '^(\.github/|docs/)?code_of_conduct(\.[a-z]+)?$') security=$(one '^(\.github/|docs/)?security(\.[a-z]+)?$') issue_template=$(one '^(\.github/|docs/)?issue_template(\.md|/[^/]+\.(md|ya?ml))$') pr_template=$(one '^(\.github/|docs/)?pull_request_template(\.md|/[^/]+\.md)$')"
ig=no; grep -Eqs '^[[:space:]]*/?\.idd(/|/cache/?)?[[:space:]]*$' .gitignore && ig=yes
echo "L7 idd_config=$(one '^\.idd\.yml$') legacy_config=$(one '^\.gitissue\.yml$') cache_ignored=$ig"
for s in devops-pipeline code-analysis-setup verify-setup agent-config test-coverage oss-ready init-idd; do
  p=missing
  for b in "$here/.." "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" "$HOME/.claude/skills" "$HOME/.agents/skills" "$HOME/.codex/skills"; do
    [ -f "$b/$s/SKILL.md" ] && { p="$(cd "$b/$s" && pwd)/SKILL.md"; break; }
  done
  [ "$p" = missing ] && command -v asm >/dev/null 2>&1 && p=lease
  echo "skill $s=$p"
done
```

## Status rules

Give each layer the first status whose rule matches, reading left to right. Cite the survey values behind it in the menu's Evidence column.

| # | `n/a` | `missing` | `partial` | `stale` | `ready` |
|---|---|---|---|---|---|
| 1 | — | no hook config and no CI of any kind | a hook config without any CI, any CI without a hook config, or a hook config with `installed=no` | — | a hook config with `installed=yes`, and CI (`github_ci` or `other_ci`) |
| 2 | — | all four `no` | one to three `yes`: name each `no` | — | all four `yes` |
| 3 | no verify skill and `app_signals=none` | no verify skill | — | `cmd_changes` above 0 | a verify skill, `cmd_changes=0` or `uncommitted` |
| 4 | — | no `AGENTS.md` and no CLAUDE file | a CLAUDE file but no `AGENTS.md`, any `no-import`, or `AGENTS.md` at 150 lines or more | `cmd_changes` above 0 | otherwise |
| 5 | `manifests=none` | `test_files=0` | tests, and coverage `none`, `unparsed` or below `threshold` (after a layer 5 step: *Coverage after a layer 5 step* below) | — | coverage at or above `threshold` |
| 6 | — | `license`, `contributing`, `conduct`, `security`, `issue_template` and `pr_template` all `none` (a README alone does not count) | any of the seven values `none`: name each | — | none of the seven is `none` |
| 7 | — | `idd_config=none` and `legacy_config=none` | a `legacy_config` without an `idd_config`, or an `idd_config` with `cache_ignored=no` | — | an `idd_config` with `cache_ignored=yes` |

- `cmd_changes` counts the commits since the file last changed that touched CI, task runners or hook config: the commands an agent runs may have moved. Changes to package manifests do not count, because dependency bumps would flag every repo.
- A coverage report is from an earlier run and may be out of date. Say so in the Evidence column; `test-coverage` measures again in its own Step 1. `.coverage` (Python) is `unparsed`.
- **Coverage after a layer 5 step.** `test-coverage` deletes the coverage files it created, so the second survey often prints `none` even though the step succeeded. When a layer 5 step ran in this run and the second survey prints `none` or `unparsed`, use the final total from `test-coverage`'s report as the coverage, compare it with `threshold`, and label it "reported by test-coverage". The step reported no total → keep the surveyed value. Under Uncertainty, say that a later run will read `none` again, because the report was cleaned up.
- Layer 6 matches file names only, in any letter case, at the root, in `.github/` or in `docs/`. `oss-ready` also checks `docs/`, the manifest fields and `.gitignore`, and writes only what is missing.
- Layer 7: `legacy_config` is a `.gitissue.yml` from before IDD's rename; `init-idd` migrates it. `cache_ignored` reads the repo's own `.gitignore` for `.idd/` or `.idd/cache/`.
- Layer 1 with `other_ci` only: CI outside GitHub is out of `devops-pipeline`'s scope, so the layer is about hooks only.

## Recommendation rules

1. `missing`, `partial` and `stale` layers are recommended.
2. A `ready` layer gets a number but is not recommended; its handoff runs the skill's audit or update path.
3. An `n/a` layer, and a layer whose skill line says `missing`, gets no number. Print the reason or the install command instead.
4. When any of layers 1–3 is recommended, recommend layer 4 too, unless it is `n/a` or its skill is missing: `AGENTS.md` should list the commands those steps add.

## Edge cases

- **Monorepo** (`monorepo=yes`): the survey reads the git toplevel only. Say so in the menu. Each skill asks its own scope question.
- **No commits yet** (`head=none`): end `BLOCKED` after the survey and ask for a first commit. Snapshots, branches and step commits need one.
- **Husky or lefthook** (`hook_manager`): `pre-commit install` refuses to run beside them. The handoff tells layers 1 and 2 to keep that manager.
- **Uncommitted work at the start** (`dirty` above 0): the pre-run snapshot lists it, and no step commit includes it.
- **Private repo**: the survey makes no network call, so it cannot read the repo's visibility, and it recommends a `missing` layer 6 like any other layer. Say so in the menu (`menu-and-report.md`). `oss-ready` reads the visibility itself with `gh` and asks before it adds community files to a private repo; without `gh` it records the visibility as unknown and continues.
- **The survey looks wrong** for a layer (a heuristic missed an app entry point or a linter): the user can run that skill directly. Never change a status by hand to make a layer selectable.
