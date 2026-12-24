#!/usr/bin/env bash
# scripts/validate-cleanup.sh: run every documented clean-up block on a fixture.
#
# A clean-up block is a fenced bash block in skills/**/*.md whose first line is
#   # clean-up: <glob>        the run folder's name, relative to the temp directory
# and whose second line sets run_dir to a <placeholder>. Each block must delete the
# run's own folder and nothing else: a sibling folder, a nested path, a symlink, a
# folder with another name, the temp directory itself, a missing or an empty path
# all have to survive. Every block runs in bash, and in zsh when it is installed.
#
# A block runs only after it matched the template below word for word (its glob, its
# indentation and the placeholder aside), so an edited block fails without running.
# Usage: scripts/validate-cleanup.sh   (no arguments; exit 1 on any failure)
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1

work="$(mktemp -d "${TMPDIR:-/tmp}/validate-cleanup.XXXXXX")" || exit 1
trap 'rm -rf -- "$work"' EXIT
shells=(bash)
if command -v zsh >/dev/null 2>&1; then shells+=(zsh); fi

fail() { echo "FAIL $1" >&2; echo x >>"$work/failures"; }

# The one clean-up block. @NAME@ is the last part of the glob, @PARENT@ the part before
# it with a leading "/" (empty when the run folder sits directly in the temp directory).
cat >"$work/template.sh" <<'EOF'
tmp="$(cd -- "${TMPDIR:-/tmp}@PARENT@" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/@NAME@) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name '@NAME@' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
EOF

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

# A second guard behind the template match: this rm refuses every path outside the
# fixture, so a wrong template fails the test. "du" on a real folder is skipped too.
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
  local block="$work/block-$1.sh" src glob indent parent shell name t own other bad before out gone
  lab="$work/lab-$1"; mkdir "$lab"
  src="$(cat "$work/block-$1.src")"
  glob="$(sed -n '1s/^[[:space:]]*# clean-up: //p' "$block")"
  case "$glob" in
    /* | *..* | '*'* | */'*'*/* | '' | *[!A-Za-z0-9._*/-]*) fail "$src: unsafe glob '$glob'"; return ;;
  esac
  if ! sed -n '2p' "$block" | grep -qE '^[[:space:]]*run_dir="<[^"$`]*>"$'; then fail "$src: line 2 must set run_dir to a placeholder"; return; fi
  indent="$(sed -n '1s/^\([[:space:]]*\).*/\1/p' "$block")"
  parent="${glob%/*}"; if [ "$parent" = "$glob" ]; then parent=""; else parent="/$parent"; fi
  sed -e "s|@NAME@|${glob##*/}|g" -e "s|@PARENT@|$parent|g" "$work/template.sh" >"$lab/want.sh"
  sed -e '1,2d' -e "s/^$indent//" "$block" >"$lab/got.sh"
  if ! diff "$lab/want.sh" "$lab/got.sh" >"$lab/diff"; then
    fail "$src: the '$glob' block differs from the template, not run: $(cat "$lab/diff")"; return
  fi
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

    # An idle leftover is listed and kept: with a test that matches nothing, every
    # folder is idle ("-ctime -0" is not portable: GNU find still matches new files).
    sed 's/-ctime -1 /-name no-such-name /' "$block" >"$lab/idle.sh"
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
