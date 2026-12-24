#!/usr/bin/env bash
# scripts/validate-cleanup.sh: run every documented clean-up block on a fixture.
#
# A clean-up block is a fenced bash block in skills/**/*.md whose first line is
#   # clean-up: <glob>        the run folder's name, relative to the temp directory
# and whose second line sets run_dir to a <placeholder>. Each block must delete the
# run's own folder and nothing else: a sibling folder, a nested path, a symlink, a
# folder with another name, the temp directory itself, a missing or an empty path
# all have to survive. Every block runs in bash, and in zsh when it is installed.
# Usage: scripts/validate-cleanup.sh   (no arguments; exit 1 on any failure)
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1

work="$(mktemp -d "${TMPDIR:-/tmp}/validate-cleanup.XXXXXX")" || exit 1
trap 'rm -rf -- "$work"' EXIT
shells=(bash)
if command -v zsh >/dev/null 2>&1; then shells+=(zsh); fi

fail() { echo "FAIL $1" >&2; echo x >>"$work/failures"; }

# One file per block: block-<n>.sh, with its source file in block-<n>.src.
count=0
while IFS= read -r md; do
  awk -v out="$work/new" '
    /^[[:space:]]*```bash[[:space:]]*$/ { inside = 1; first = 1; next }
    /^[[:space:]]*```[[:space:]]*$/ { if (keep) close(file); inside = 0; keep = 0; next }
    inside && first { first = 0; line = $0; sub(/^[[:space:]]+/, "", line)
      if (line ~ /^# clean-up: /) { keep = 1; n++; file = out "-" n } }
    inside && keep { print > file }
  ' "$md"
  # A marker outside an extracted block (another fence, not the first line) must not pass unseen.
  markers="$(grep -cE '^[[:space:]]*# clean-up: ' "$md")"; found=0
  for piece in "$work"/new-*; do
    [ -e "$piece" ] || continue
    found=$((found + 1)); count=$((count + 1))
    mv "$piece" "$work/block-$count.sh"
    printf '%s\n' "$md" >"$work/block-$count.src"
  done
  [ "$found" -eq "$markers" ] || fail "$md: $markers clean-up marker(s) but $found block(s) extracted; the marker must be the first line of a \`\`\`bash fence"
done < <(git grep --untracked -l '# clean-up: ' -- 'skills/*.md')

if [ "$count" -eq 0 ]; then echo "validate-cleanup: no clean-up block found" >&2; exit 1; fi

# Every block runs behind this rm: a wrong check must fail the test, never delete a
# real file. "du" on a real folder is skipped too.
sandbox="$(cd "$work" && pwd -P)"
cat >"$work/shim.sh" <<'EOF'
rm() {
  for arg in "$@"; do
    case "$arg" in
      */../* | */..) echo "RM-OUTSIDE $arg"; return 1 ;;
      -* | "$SANDBOX"/*) ;;
      *) echo "RM-OUTSIDE $arg"; return 1 ;;
    esac
  done
  command rm "$@"
}
du() { case "$2" in "$SANDBOX"/*) command du "$@" ;; esac; }
EOF

# run_block <shell> <block> <temp dir> <run_dir value>...   one shell run, all values
run_block() {
  local shell="$1" block="$2" temp="$3"
  shift 3
  { cat "$work/shim.sh"
    echo 'block() {'
    awk '/^[[:space:]]*run_dir=/ && !done { print "run_dir=\"$1\""; done = 1; next } { print }' "$block"
    echo '}'
    echo 'for value in "$@"; do block "$value"; done'
  } >"$lab/run.sh"
  (cd "$lab" && SANDBOX="$sandbox" TMPDIR="$temp" "$shell" "$lab/run.sh" "$@" 2>&1)
}

# check_block <n>: runs in its own subshell and folder, so the blocks run in parallel.
check_block() {
  local block="$work/block-$1.sh" src glob shell name t own other parent bad before out gone
  lab="$work/lab-$1"; mkdir "$lab"
  src="$(cat "$work/block-$1.src")"
  glob="$(sed -n '1s/^[[:space:]]*# clean-up: //p' "$block")"
  case "$glob" in
    /* | *..* | '*'* | */'*'*/* | '') fail "$src: unsafe glob '$glob'"; return ;;
  esac
  if ! sed -n '2p' "$block" | grep -q 'run_dir="<'; then fail "$src: line 2 must set run_dir to a placeholder"; return; fi
  for shell in "${shells[@]}"; do
    name="$src ($shell)"
    t="$lab/tmp dir"
    rm -rf -- "$t" "$lab/outside"
    own="$t/${glob%\*}own1"
    other="$t/${glob%\*}other2"
    parent="$(dirname "$own")"
    mkdir -p "$own/sub" "$other/sub" "$lab/outside/sub" "$parent/unrelated-name"
    touch "$own/f" "$other/f" "$lab/outside/f" "$parent/unrelated-name/f"
    ln -s "$lab/outside" "$t/${glob%\*}link3"
    ln -s "$other" "$t/${glob%\*}link4"

    # Refused: nothing may disappear.
    bad=("" "." "$t" "$parent" "$own/sub" "$own/.." "$lab/outside" "$t/${glob%\*}link3"
      "$t/${glob%\*}link3/" "$t/${glob%\*}link4" "$t/${glob%\*}link4/" "$t/${glob%\*}missing" "/")
    # A folder beside the run's with another name (only when the glob names one).
    if [ "${glob##*/}" != '*' ]; then bad+=("$parent/unrelated-name"); fi
    before="$(find "$lab/outside" "$t" | sort)"
    out="$(run_block "$shell" "$block" "$t" "${bad[@]}")"
    case "$out" in *RM-OUTSIDE*) fail "$name: tried to delete a real path: $out" ;; esac
    gone="$(comm -23 <(printf '%s\n' "$before") <(find "$lab/outside" "$t" | sort))"
    [ -z "$gone" ] || fail "$name: a refused run_dir still deleted: $gone"
    # With no temp folder to compare against, every path is refused.
    out="$(run_block "$shell" "$block" "$lab/no-such-dir" /usr)"
    case "$out" in *RM-OUTSIDE*) fail "$name: accepts /usr when the temp folder is missing" ;; esac

    # Accepted: the run's folder goes, everything else stays.
    out="$(run_block "$shell" "$block" "$t" "$own")"
    [ ! -e "$own" ] || fail "$name: did not delete its own folder: $out"
    [ -e "$other/f" ] && [ -e "$lab/outside/f" ] && [ -L "$t/${glob%\*}link3" ] ||
      fail "$name: deleted more than its own folder"
    case "$out" in *other2*) fail "$name: listed a folder used in the last day" ;; esac

    # An idle leftover is listed and kept ("-ctime -0" makes every folder idle).
    sed 's/-ctime -1 /-ctime -0 /' "$block" >"$lab/idle.sh"
    out="$(run_block "$shell" "$lab/idle.sh" "$t" "$own")"
    case "$out" in *other2*) ;; *) fail "$name: did not list an idle leftover" ;; esac
    [ -e "$other/f" ] || fail "$name: deleted an idle leftover without asking"
  done
}

for i in $(seq 1 "$count"); do check_block "$i" & done
wait
failures=0
if [ -e "$work/failures" ]; then failures="$(wc -l <"$work/failures" | tr -d ' ')"; fi
if [ "$failures" -gt 0 ]; then echo "validate-cleanup: $failures failure(s) in $count block(s)" >&2; exit 1; fi
echo "validate-cleanup: $count block(s) pass in ${shells[*]}"
