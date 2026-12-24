#!/usr/bin/env bash
# scripts/affected-tests.sh: run the unittest suites a push or pull request affects.
#
# A suite is meta/<key>/tests (key: a skill name, or <umbrella>/<child> for a suite
# child). A changed path under skills/<key>/ or meta/<key>/ selects that suite, so
# a deleted file selects it too. pre-commit exports PRE_COMMIT_FROM_REF and
# PRE_COMMIT_TO_REF on pre-push and with --from-ref/--to-ref (the CI guard). With
# no range (--all-files, the default-branch full run), or when this script
# changes, every suite runs. A selected suite that runs no test fails the hook.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1

suites=$(git ls-files 'meta/*/tests/test_*.py' 'meta/*/*/tests/test_*.py' |
  sed -E 's#^meta/(.+)/tests/[^/]+$#\1#' | sort -u)

from="${PRE_COMMIT_FROM_REF:-}"; to="${PRE_COMMIT_TO_REF:-}"
if [ -z "$from" ] || [ -z "$to" ]; then
  echo "affected-tests: no ref range; running every suite."
  selected="$suites"
else
  changed=$(git diff --name-only --no-renames "$from" "$to") || {
    echo "affected-tests: git diff $from $to failed" >&2; exit 1; }
  if printf '%s\n' "$changed" | grep -qx 'scripts/affected-tests.sh'; then
    echo "affected-tests: the selector itself changed; running every suite."
    selected="$suites"
  else
    selected=$(while IFS= read -r key; do
      [ -n "$key" ] || continue
      if printf '%s\n' "$changed" | grep -qE "^(skills|meta)/$key/"; then echo "$key"; fi
    done <<<"$suites")
  fi
fi

if [ -z "$selected" ]; then
  echo "affected-tests: no skill with a test suite changed; nothing to run."
  exit 0
fi

failed=()
while IFS= read -r key; do
  echo "== meta/$key/tests"
  # unittest exits 5 when it ran no test: a broken suite must not pass as green.
  # /dev/null: a test's child (ffmpeg) would otherwise read the suite names from this loop's stdin.
  (cd "meta/$key" && python3 -m unittest discover -s tests -p 'test_*.py' </dev/null) || failed+=("$key")
done <<<"$selected"

if [ ${#failed[@]} -gt 0 ]; then
  echo "affected-tests: failed (or ran no test): ${failed[*]}" >&2
  exit 1
fi
