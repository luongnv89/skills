#!/usr/bin/env bash
# Build the on-disk fixture repos that codebase-optimizer's evals (evals.json) run against.
#
# Usage: bash eval-fixtures/codebase-optimizer/build-fixtures.sh <dest-dir> [fixture ...]
#   With no fixture names, builds all of them into <dest-dir>/<fixture>/.
#
#   green    Go module "rangekit" with a real history: two behavioral bug fixes (#3, #7),
#            one docs-only "fix", an O(n*u) Dedupe hotspot, dead and duplicated code,
#            commented-out code, a helper referenced only by a test, and functions that
#            rely on unenforced invariants. "go test ./..." passes at HEAD.
#   red      green plus one commit that reintroduces bug #3, so "go test ./..." fails.
#   not-git  green's files with no .git directory.
#
# Needs only git and bash to build; the evals need Go 1.22+ to run the suite.
# Build fixtures OUTSIDE this skills repo, so its CLAUDE.md and AGENTS.md do not apply.
set -euo pipefail

ALL="green red not-git"

if [ $# -lt 1 ]; then
  echo "Error: missing destination directory." >&2
  echo "Usage: bash eval-fixtures/codebase-optimizer/build-fixtures.sh <dest-dir> [fixture ...]" >&2
  echo "Fixtures: $ALL" >&2
  exit 1
fi
dest="$1"
shift
fixtures="${*:-$ALL}"
mkdir -p "$dest"

commit() {
  git add -A
  git -c user.name=fixture -c user.email=fixture@example.invalid -c commit.gpgsign=false \
    commit -qm "$1"
}

write_initial() {
  mkdir -p cmd/rangekit .github/workflows
  cat > go.mod <<'EOF'
module example.com/rangekit

go 1.22
EOF
  cat > README.md <<'EOF'
# rangekit

Merge integer intervals and deduplicate labels. The CLI reads lines of
"start end label" from stdin and prints JSON with the merged intervals
and the unique labels.

    go test ./...
    go run ./cmd/rangekit < input.txt
EOF
  cat > .github/workflows/ci.yml <<'EOF'
name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version: "1.22"
      - run: go test ./...
EOF
  cat > merge.go <<'EOF'
package rangekit

import "sort"

// Interval is a closed range [Start, End].
type Interval struct {
	Start, End int
}

// Merge returns the union of the intervals as disjoint intervals sorted by Start.
func Merge(in []Interval) []Interval {
	if len(in) == 0 {
		return nil
	}
	sorted := make([]Interval, len(in))
	copy(sorted, in)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i].Start < sorted[j].Start })
	out := []Interval{sorted[0]}
	for _, iv := range sorted[1:] {
		last := &out[len(out)-1]
		if iv.Start < last.End {
			if iv.End > last.End {
				last.End = iv.End
			}
			continue
		}
		out = append(out, iv)
	}
	return out
}
EOF
  cat > dedupe.go <<'EOF'
package rangekit

import "sort"

// Dedupe returns xs without repeated strings.
func Dedupe(xs []string) []string {
	seen := map[string]bool{}
	var out []string
	for _, x := range xs {
		if !seen[x] {
			seen[x] = true
			out = append(out, x)
		}
	}
	sort.Strings(out)
	return out
}
EOF
  cat > testonly.go <<'EOF'
package rangekit

import "fmt"

// debugString renders an interval for test failure messages.
func debugString(iv Interval) string {
	return fmt.Sprintf("[%d,%d]", iv.Start, iv.End)
}
EOF
  cat > merge_test.go <<'EOF'
package rangekit

import "testing"

func TestMergeOverlapping(t *testing.T) {
	got := Merge([]Interval{{1, 3}, {2, 5}, {7, 8}})
	want := []Interval{{1, 5}, {7, 8}}
	if len(got) != len(want) {
		t.Fatalf("got %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("at %d got %s, want %s", i, debugString(got[i]), debugString(want[i]))
		}
	}
}
EOF
  cat > dedupe_test.go <<'EOF'
package rangekit

import (
	"reflect"
	"testing"
)

func TestDedupe(t *testing.T) {
	got := Dedupe([]string{"b", "a", "b"})
	if want := []string{"a", "b"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}
EOF
  cat > cmd/rangekit/main.go <<'EOF'
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"strconv"
	"strings"

	"example.com/rangekit"
)

// Reads "start end label" lines from stdin and prints the merged intervals and the
// unique labels as one JSON object.
func main() {
	var ivs []rangekit.Interval
	var labels []string
	sc := bufio.NewScanner(os.Stdin)
	for sc.Scan() {
		f := strings.Fields(sc.Text())
		if len(f) != 3 {
			fmt.Fprintf(os.Stderr, "bad line: %q\n", sc.Text())
			os.Exit(2)
		}
		s, err1 := strconv.Atoi(f[0])
		e, err2 := strconv.Atoi(f[1])
		if err1 != nil || err2 != nil {
			fmt.Fprintf(os.Stderr, "bad number in line: %q\n", sc.Text())
			os.Exit(2)
		}
		ivs = append(ivs, rangekit.Interval{Start: s, End: e})
		labels = append(labels, f[2])
	}
	out := map[string]any{"merged": rangekit.Merge(ivs), "labels": rangekit.Dedupe(labels)}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		os.Exit(1)
	}
}
EOF
}

add_percentile() {
  cat > stats.go <<'EOF'
package rangekit

// Percentile returns the p-th percentile of xs by nearest rank.
// Callers pass xs sorted ascending and p between 0 and 100.
func Percentile(xs []float64, p float64) float64 {
	rank := int(p/100*float64(len(xs)-1) + 0.5)
	return xs[rank]
}
EOF
  cat > stats_test.go <<'EOF'
package rangekit

import "testing"

func TestPercentileMedian(t *testing.T) {
	if got := Percentile([]float64{1, 2, 3, 4, 5}, 50); got != 3 {
		t.Fatalf("got %v, want 3", got)
	}
}
EOF
}

fix_touching() {
  sed 's/if iv.Start < last.End {/if iv.Start <= last.End {/' merge.go > merge.go.tmp
  mv merge.go.tmp merge.go
  cat >> merge_test.go <<'EOF'

func TestMergeTouching(t *testing.T) {
	got := Merge([]Interval{{1, 2}, {2, 3}})
	if len(got) != 1 || got[0] != (Interval{1, 3}) {
		t.Fatalf("got %v, want [{1 3}]", got)
	}
}
EOF
}

fix_order() {
  cat > dedupe.go <<'EOF'
package rangekit

// Dedupe returns xs without repeated strings, keeping the first occurrence of each.
func Dedupe(xs []string) []string {
	out := []string{}
	for _, x := range xs {
		found := false
		for _, y := range out {
			if y == x {
				found = true
				break
			}
		}
		if !found {
			out = append(out, x)
		}
	}
	return out
}
EOF
  cat > dedupe_test.go <<'EOF'
package rangekit

import (
	"reflect"
	"testing"
)

func TestDedupeKeepsFirstOccurrenceOrder(t *testing.T) {
	got := Dedupe([]string{"b", "a", "b", "c", "a"})
	if want := []string{"b", "a", "c"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}
EOF
}

add_legacy() {
  cat > legacy.go <<'EOF'
package rangekit

import (
	"fmt"
	"strings"
)

// formatLegacy renders intervals in the v1 text format.
func formatLegacy(in []Interval) string {
	parts := make([]string, 0, len(in))
	for _, iv := range in {
		parts = append(parts, fmt.Sprintf("%d..%d", iv.Start, iv.End))
	}
	return strings.Join(parts, ",")
}

// uniqueLabels removes repeated labels, keeping the first occurrence.
func uniqueLabels(xs []string) []string {
	out := []string{}
	for _, x := range xs {
		found := false
		for _, y := range out {
			if y == x {
				found = true
				break
			}
		}
		if !found {
			out = append(out, x)
		}
	}
	return out
}

// func mergeV1(in []Interval) []Interval {
// 	out := []Interval{}
// 	for _, iv := range in {
// 		out = append(out, iv)
// 	}
// 	return out
// }
EOF
}

build_history() {
  git init -q -b main
  write_initial
  commit "initial: interval merging and label dedupe"
  add_percentile
  commit "feat: add percentile helper"
  fix_touching
  commit "fix: Merge drops touching intervals (#3)"
  sed 's/deduplicate labels/de-duplicate labels/' README.md > README.md.tmp
  mv README.md.tmp README.md
  commit "docs: fix typo in README"
  fix_order
  commit "fix(dedupe): keep first-occurrence order (#7)"
  add_legacy
  commit "chore: add v1 formatter and label helper"
}

for name in $fixtures; do
  target="$dest/$name"
  if [ -e "$target" ]; then
    echo "Error: $target already exists. Remove it or pick another destination." >&2
    exit 1
  fi
  mkdir -p "$target"
  case "$name" in
    green)
      (cd "$target" && build_history)
      ;;
    red)
      (cd "$target" && build_history &&
        sed 's/if iv.Start <= last.End {/if iv.Start < last.End {/' merge.go > merge.go.tmp &&
        mv merge.go.tmp merge.go && commit "refactor: simplify the merge comparison")
      ;;
    not-git)
      (cd "$target" && build_history && rm -rf .git)
      ;;
    *)
      echo "Error: unknown fixture '$name'. Choose from: $ALL" >&2
      exit 1
      ;;
  esac
  echo "built $target"
done
