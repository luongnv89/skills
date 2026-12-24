# Subagent Architecture

When the Agent tool is available, this skill uses a 4-phase, multi-agent architecture optimized for large codebases. Each agent is self-contained, with clear responsibilities and structured outputs that can be reviewed independently.

## Run folder

Before Phase 1, the main conversation creates one temp folder and passes the printed path to each agent as `<run_dir>`:

```bash
mktemp -d "${TMPDIR:-/tmp}/appstore-review-checker.XXXXXX"
```

## Phase 1: Project Explorer Agent

**Purpose:** Read all project files and build a structured app-profile.json inventory.

**Before spawning (main conversation):** a subagent cannot ask the user, so the main conversation handles the live-listing offer itself. If `command -v asc` succeeds, ask the question in `references/live-metadata.md` → _When to offer_, then pass the answer (approved or declined), the app ID, the platform (`IOS` or `MAC_OS`), and the version being submitted (if the user named one) in the explorer's prompt. Without `asc`, pass "no live listing".

This agent:
- Scans Xcode project configuration (pbxproj, targets, frameworks)
- Reads Info.plist, entitlements, dependency files (Podfile, Package.swift)
- Analyzes source code for permission/API usage patterns
- Creates app-profile.json: a complete machine-readable inventory of the app's capabilities and patterns

**Output artifact:** `<run_dir>/app-profile.json`

## Phase 2: Guideline Auditor Agent

**Purpose:** Apply 150+ App Store guidelines against the app profile.

This agent:
- Reads app-profile.json
- Applies each guideline from `references/guidelines.md`
- Produces per-guideline verdicts: PASS, FAIL, WARNING, or N/A
- Creates audit-results.json: structured verdicts with evidence and remediation guidance

**Output artifact:** `<run_dir>/audit-results.json`

## Phase 3: Report Writer Agent

**Purpose:** Format audit results into a human-readable markdown report.

This agent:
- Reads audit-results.json
- Groups FAILs by severity, highlights top rejection triggers
- Generates APPSTORE_AUDIT.md with verdict summary, critical issues, warnings, and pre-submission checklist
- Provides actionable fix guidance for each failure

**Output artifact:** `<project>/APPSTORE_AUDIT.md`

## Phase 4: Fixer Agent (Optional)

**Purpose:** Apply code-level fixes for user-approved failures.

This agent:
- Receives user-approved FAIL guideline IDs from the report
- Implements fixes in Swift/Objective-C code and Info.plist
- Handles: missing privacy descriptions, restore purchases, account deletion UI, deprecated APIs, etc.
- Does NOT touch metadata or entitlements (those require App Store Connect or Xcode)

**Output:** Modified source files with git-ready changes.

## Data Flow

```
Project Files
    ↓
[Project Explorer] → app-profile.json
    ↓
[Guideline Auditor] → audit-results.json
    ↓
[Report Writer] → APPSTORE_AUDIT.md
    ↓
(User approves fixes)
    ↓
[Fixer] → Source code changes
```

## Clean-up

Run this block right before the Final Report on every end: report written, an agent failed, the user stopped the run. An offer to fix may still be waiting: the Fixer reads `APPSTORE_AUDIT.md`, not this folder. Do not run it in single-conversation mode, which creates no folder, or while Phases 1–3 are still running. `APPSTORE_AUDIT.md` is in the project and always stays.

```bash
# clean-up: appstore-review-checker.*
run_dir="<the folder path this run printed>"
tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"; real="$(cd -- "${run_dir:-/nonexistent}" 2>/dev/null && pwd -P)"
ok=""; case "$real" in "$tmp"/*/*) ;; "$tmp"/appstore-review-checker.*) [ -z "$tmp" ] || [ -L "${run_dir%/}" ] || ok=1 ;; esac
if [ -n "$ok" ]; then du -sh "$real"; rm -rf -- "$real"; else echo "not deleted, check failed: $run_dir"; fi
# Older leftovers, idle for a day: listed only.
find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'appstore-review-checker.*' -user "$(id -un)" | while IFS= read -r old; do
  [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
done
```

Name each older folder it lists, with its size, on the `Decision:` line. Delete one only after the user says yes, by running the block again with that path as `run_dir`. Do the same for an untracked `app-profile.json` or `audit-results.json` in the project root (versions before 1.9.0 wrote them there): list them, and delete each by name only on a yes. If a deletion is denied or fails, do not try another way: report the path and size.

## Modes

This skill has two modes:

- **With Subagent Architecture (Recommended):** If the Agent tool is available, the audit runs via a 4-phase subagent workflow for maximum accuracy and depth.
- **Without Subagent Tool (Fallback):** If Agent is not available, run a complete audit in a single conversation. The end result (`APPSTORE_AUDIT.md`) is the same.
