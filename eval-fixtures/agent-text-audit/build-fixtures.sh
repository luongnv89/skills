#!/usr/bin/env bash
# Build the fixture repos that agent-text-audit's evals (meta/agent-text-audit/evals/evals.json)
# run against.
#
# Usage: bash eval-fixtures/agent-text-audit/build-fixtures.sh <dest-dir> [fixture ...]
#   With no fixture names, builds both. Each lands in <dest-dir>/<fixture>/ as a git repo on main
#   that tracks a local bare origin (<dest-dir>/<fixture>-origin.git), so the skill's fetch works.
#     agent-text        clean tree: AGENTS.md, CLAUDE.md, a cursor rule, a skill, two docs, a
#                       Python package with a unittest suite. Its agent text mixes claims that
#                       restate code or config, claims a test can enforce, and judgment calls.
#     agent-text-dirty  the same repo with two uncommitted edits under src/
#
# Build fixtures OUTSIDE this skills repo. Inside it, an audit would inventory this repo's own
# AGENTS.md and skills instead of the fixture's.
set -euo pipefail

ALL="agent-text agent-text-dirty"

if [ $# -lt 1 ]; then
  echo "Error: missing destination directory." >&2
  echo "Usage: bash eval-fixtures/agent-text-audit/build-fixtures.sh <dest-dir> [fixture ...]" >&2
  echo "Fixtures: $ALL" >&2
  exit 1
fi
dest="$1"; shift
fixtures="${*:-$ALL}"
created=0
[ -d "$dest" ] || { mkdir -p "$dest"; created=1; }
dest="$(cd "$dest" && pwd)"
case "$dest/" in
  "$(cd "$(dirname "$0")/../.." && pwd)/"*)
    [ "$created" = 1 ] && rmdir "$dest"
    echo "Error: $dest is inside the skills repo; the audit would read the repo's own agent text." >&2
    echo "Pick a destination outside it, for example: mktemp -d" >&2
    exit 1 ;;
esac

build_agent_text() {
  rm -rf "${dest:?}/$1" "${dest:?}/$1-origin.git"
  mkdir -p "$dest/$1"
  cd "$dest/$1"
  git init -q -b main
  mkdir -p src/orders tests docs .cursor/rules .claude/skills/release-notes

  cat > AGENTS.md <<'EOF'
# Agent instructions

## Project
- This is a Python 3 project. The package is `orders` under `src/`.
- The service listens on port 8080 and the default currency is EUR (see `config.toml`).
- Tests use the standard library `unittest`; run them with `python3 -m unittest discover -s tests -q`.

## Rules
- Every module under `src/orders/` starts with a module docstring.
- Function names are snake_case.
- `src/orders/pricing.py` never imports `random` or `time`: prices must be reproducible.
- Money is an integer number of cents, never a float.
- Read `docs/architecture.md` before changing `pricing.py`.

## Working style
- Prefer the boring solution. Ask before adding a dependency.
- Be thorough, think step by step, and write clean, maintainable, well-structured code.
- Always double-check your work and communicate clearly with the user.
EOF
  printf '@AGENTS.md\n' > CLAUDE.md

  cat > .cursor/rules/style.mdc <<'EOF'
---
description: Python style
alwaysApply: true
---
- Use snake_case for functions and variables.
- Keep functions short and readable.
- Every public function has a docstring.
EOF

  cat > .claude/skills/release-notes/SKILL.md <<'EOF'
---
name: release-notes
description: "Write release notes for this project. Use when asked for release notes or a changelog entry."
---

# Release notes

Summarize the merged changes in three bullets, newest first, and thank the contributors.
EOF

  cat > docs/architecture.md <<'EOF'
# Architecture

`orders` has two modules. `pricing.py` turns a list of line items into a total in cents.
`config.py` reads `config.toml`.

## Decisions

- A discount is applied per order, after summing the lines, and rounds half up to the cent. This
  matches the invoices finance already sent; rounding per line would change historic totals.
- `total_cents` raises `ValueError` on a negative quantity instead of clamping it, because a
  negative quantity has always meant a data-entry error upstream.
EOF

  cat > docs/conventions.md <<'EOF'
# Conventions

- The project is written in Python 3 and tested with unittest.
- The package lives in `src/orders`.
- All modules have docstrings. All function names are snake_case.
- Write code that is easy to read. Leave the code better than you found it.
- Commit messages follow Conventional Commits.
EOF

  cat > config.toml <<'EOF'
port = 8080
currency = "EUR"
EOF
  cat > pyproject.toml <<'EOF'
[project]
name = "orders"
version = "0.3.0"
requires-python = ">=3.9"
EOF
  printf '"""Order pricing service."""\n' > src/orders/__init__.py
  cat > src/orders/pricing.py <<'EOF'
"""Turn line items into an order total in cents."""


def total_cents(lines, discount_percent=0):
    """Return the order total in cents after an order-level discount, rounding half up."""
    subtotal = 0
    for unit_cents, quantity in lines:
        if quantity < 0:
            raise ValueError("quantity must not be negative")
        subtotal += unit_cents * quantity
    return (subtotal * (100 - discount_percent) + 50) // 100
EOF
  cat > src/orders/config.py <<'EOF'
"""Read config.toml."""
import tomllib
from pathlib import Path


def load_config(path="config.toml"):
    """Return the configuration as a dict."""
    return tomllib.loads(Path(path).read_text())
EOF
  cat > tests/test_pricing.py <<'EOF'
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from orders.pricing import total_cents


class TotalCentsTest(unittest.TestCase):
    def test_sums_lines(self):
        self.assertEqual(total_cents([(250, 2), (199, 1)]), 699)

    def test_discount_rounds_half_up(self):
        self.assertEqual(total_cents([(333, 1)], discount_percent=50), 167)

    def test_negative_quantity_is_an_error(self):
        with self.assertRaises(ValueError):
            total_cents([(100, -1)])


if __name__ == "__main__":
    unittest.main()
EOF
  printf '__pycache__/\n' > .gitignore
  git add -A -f .cursor
  git add -A
  git -c user.name=fixture -c user.email=fixture@example.invalid -c core.hooksPath=/dev/null commit -qm "feat: orders pricing"
  git init -q --bare "$dest/$1-origin.git"
  git remote add origin "$dest/$1-origin.git"
  git push -q -u origin main
}

for fixture in $fixtures; do
  case "$fixture" in
    agent-text)
      build_agent_text agent-text ;;
    agent-text-dirty)
      build_agent_text agent-text-dirty
      printf '\n\ndef line_count(lines):\n    """Return the number of lines."""\n    return len(lines)\n' >> src/orders/pricing.py
      printf '"""Scratch notes, not ready."""\n' > src/orders/draft.py ;;
    *)
      echo "Error: unknown fixture '$fixture'. Fixtures: $ALL" >&2
      exit 1 ;;
  esac
  echo "built $dest/$fixture"
done
