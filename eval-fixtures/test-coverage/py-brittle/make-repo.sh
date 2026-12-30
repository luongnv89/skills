#!/usr/bin/env bash
# Build the git history the purge evals need: bash make-repo.sh <new folder>
# The last commit fixes a real bug (unescaped product names) and adds its test,
# next to a test that does not guard the fix.
set -euo pipefail
src="$(cd -- "$(dirname -- "$0")" && pwd)"
dst="$1"
mkdir -p "$dst/tests"
cp "$src"/pyproject.toml "$src"/pages.py "$src"/playground.py "$dst/"
cp "$src"/tests/*.py "$dst/tests/"
cd "$dst"
git init -q -b main
commit() { git add -A && git -c user.name=Shop -c user.email=shop@example.invalid -c commit.gpgsign=false commit -q -m "$1"; }
sed 's/{escape(name)}/{name}/' pages.py > pages.tmp && mv pages.tmp pages.py
commit "feat: shop page"
cp "$src/pages.py" pages.py
cat >> tests/test_pages.py <<'PY'


def test_card_escapes_product_name():
    assert "<script>" not in product_card("<script>x</script>", 100, True)


def test_card_has_one_title():
    assert product_card("Mug", 100, True).count('class="title"') == 1
PY
commit "fix: escape product names on the card"
