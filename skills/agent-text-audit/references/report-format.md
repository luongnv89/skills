# Report Format

Detail for the SKILL.md Step Completion Reports and Expected output sections.

## Step completion block

```
◆ Agent Text Audit (phase 2 of 4 — prune and enforce)
··································································
  Plan confirmed:   √ pass (7 rows, 1 new-tool row declined)
  Checks proven:    √ pass (5 of 6; 1 discarded, its prose stays)
  Prose deleted:    √ pass (AGENTS.md 844 → 461 bytes)
  Suite passes:     √ pass (8 tests, same failures as before: none)
  ____________________________
  Result:           PASS
```

Check names per phase:

| Phase | Checks |
|---|---|
| 1 | Tree clean (every mode except inventory only), Synced (through prune, full audit), Inventory listed, File set confirmed, Ledger written |
| 2 | Plan confirmed, Checks proven, Prose deleted, Suite passes |
| 3 | Preflight, Rule registered, Cost confirmed, Runs built, Leak audit, Judge |
| 4 | Scorecard, Deletions confirmed, Suite passes, Status clean |

A check with nothing to do reads `√ pass (none needed)`. A check that could not run reads
`— not run (<reason>)`. A phase outside the mode prints no block. A run blocked at a
prerequisite prints no phase block: its report has the four header lines and `Mode:` only.

## PARTIAL wording

| Trigger | Wording |
|---|---|
| plan row declined | `PARTIAL — 2 plan rows declined` |
| whole plan declined | `PARTIAL — plan declined` |
| prose diff declined | `PARTIAL — prose prune declined` |
| deletion declined in Phase 4 | `PARTIAL — 3 deletions declined` |
| cost confirmation declined | `PARTIAL — ablation declined` |
| no agent CLI, or no second model | `PARTIAL — ablation not run (no headless agent CLI)` |
| unsupported transcripts | `PARTIAL — ablation unverified (transcript format not supported)` |
| too few valid runs | `PARTIAL — ablation insufficient: t1/B has 2 valid runs` |
| text cannot form three shrinking sets | `PARTIAL — ablation not run (text too small)` |

Several triggers join with `; `.

## Final report fields

- **Result** is the first line under the header. The reason names the residue or the stop point.
- **Verified** lists only checks that ran, with what they printed: the check suite before and
  after, each proven check's two exit codes, `$S opens` and `$S score`.
- **Unverified** lists checks that did not run and why: the ablation, the leak audit, a sync
  skipped as local-only, a skill, plugin or MCP server from the user's own setup that every
  condition shared.
- **Next** comes only from approvals this skill already asks for: `add a check for <claim>`,
  `approve new tool <tool>`, `push chore/agent-text-audit-<date>`, `delete <work dir>`, `delete <older work dir> (<size>)`, `run
  measure only or the full audit to test the text that remains`; and,
  after a prerequisite stop, the fix it names (`commit or stash your changes, then run again`).
  Otherwise `No approval needed`. Invent no new gates.
- **Work dir** gives the path, the size of the records left there, why they stay (`the evidence
  behind this report`) and the size of the copies deleted (`references/ablation.md` → _Clean-up_). When copies are kept (a stop to be
  resumed, or runs not yet blinded), it says so and why.
- **Agent text** counts the confirmed inventory. In inventory only and measure only, the bytes
  after equal the bytes before.
- Omit a field line whose phase was outside the mode.

## Report reader checks

- The first line after the header gives PASS, PARTIAL or BLOCKED and the reason.
- `Verified:` is separate from `Unverified:`.
- Each deleted file names what justified it: a `path:line` that restates it, a proven check, or
  the registered rule.
- `Next:` names the remaining user action or says `No approval needed`.
