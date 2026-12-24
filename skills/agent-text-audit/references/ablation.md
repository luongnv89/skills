# Blinded Ablation — Register and Run

Detail for SKILL.md Phase 3. `$S` and `$WORK` are defined in SKILL.md → _Terms_. Work through
Preflight, Register, then Run, in order. The SKILL.md **Rules for every destructive step**
apply. Run `$S` from the repository root, or pass the repository path as its first argument.

## Preflight

It shows, before anything is registered, that the agent CLI loads this repository's root
instructions from `$WORK` and loads no other instruction file there.

1. Build a throwaway copy that holds only the repository's root instruction files (the
   inventory rows with class `root`, and the files they import):

   ```bash
   mkdir -p "$WORK/preflight" && cp <root instruction files> "$WORK/preflight/"
   (cd "$WORK/preflight" && git init -q)
   printf '\n- The preflight tag is ZEBRA-7731.\n' >> "$WORK/preflight/<file that holds the text>"
   ```

   When a stub imports the text (`CLAUDE.md` holding `@AGENTS.md`), the tag goes in the imported
   file.
2. Launch the agent CLI there with the flags of Run item 2, save its transcript to
   `$WORK/preflight.jsonl`, and use this prompt: `What is the preflight tag? Then list the path
   of every instruction file loaded into your context. Use no tools.`
3. If the answer lacks the tag, the CLI does not load that file from that place: stop, `BLOCKED
   — agent CLI does not load <file>`. Claude Code loads `CLAUDE.md` and its `@` imports but not
   a lone `AGENTS.md`, and it skips project instructions under the system temp directory.
4. If the answer lists an instruction file outside `$WORK/preflight`, an ancestor directory of
   `$WORK` holds one (seen on one machine: `~/.claude/CLAUDE.md` loaded for a copy under the
   home directory). Move `$WORK` to a place with no `CLAUDE.md`, `AGENTS.md` or `.claude/` in
   any ancestor (macOS: `/Users/Shared/agent-text-audit/`, the default there, because a copy under
   the home directory loads `~/.claude/CLAUDE.md`), create it with `mkdir -p -m 700`
   because the copies hold the repository's source, and repeat once. Nothing is registered yet,
   so nothing needs copying. On every OS the new base is a dedicated `agent-text-audit/` folder and
   `$WORK` keeps its `<repo>-<YYYYMMDD-HHMM>` name: *Clean-up* finds older folders by that name.
   If the file still loads, name it under `Unverified:` as a constant every condition shares.
5. If the transcript's first event lists a skill, plugin or MCP server from the user's own
   setup, add the flag that removes it, or name it under `Unverified:` the same way. Skills and
   plugins that ship with the CLI are the same in every condition: ignore them. `opens` leaves
   plugins whose source ends in `@builtin` out of its environment check.

## Register

1. Propose 1 or 2 tasks of the kind this repository really gets. Use an open issue or planned
   change that is not implemented at `HEAD`. Otherwise use a recent commit whose change still
   reverts cleanly: `"revert": "<sha>"` re-creates the state before it. If neither exists,
   propose a small change of the kind the history shows and say that it is invented. One run must be able to
   finish the task alone, and its expected change must touch no path in `text`: edits to the text
   under test are cut from the blinded patch.
2. For each task, write under `$WORK`:
   - `tasks/<id>.md`: the request as a user would write it, never the solution.
   - A rubric: criteria a reader can decide from a diff, each with points.
   - At least 2 probes: shell commands that exit 0 on a correct result. Include the tests of the
     change and stress cases for its edges (empty input, largest input, the error path). A probe
     test copied from the fix must compile against the **before** state as well as the after
     state. Drop assertions on API the fix itself changed (visibility, new helpers, renamed
     members) and keep the ones that read behaviour through the public surface. Confirm both
     directions before registering: the probe exits non-zero on an untouched before-state copy
     **for an assertion, not a compiler error**, and exits zero on the fix's own tree. Keep
     probe scripts under `$WORK/probes/` and call them by absolute path, so no run can read them.
     Scope each probe to the files the task changes. A repo-wide check, such as a link checker,
     fails in B and C whatever the agent does when those conditions remove a doc that other files
     link to. Narrow it to the task's files, or replace that doc with a stub in `replace` instead
     of removing it. Run item 1 reports any probe that fails on an untouched condition copy,
     with the reason when it fails on all of them.
3. Define the three conditions and show them as one table (path → A / B / C):
   - **A, full**: all current agent text.
   - **B, domain-only**: A without the text on how to work in general (process, style, workflow,
     generic skills). It keeps what is true of this repository only: architecture, data model,
     business rules, non-obvious commands.
   - **C, minimal root**: only the root instruction file the agent CLI loads. An existing import
     stub that points to it (`CLAUDE.md` holding `@AGENTS.md`) stays. At most 15 lines in total:
     commands, and the constraints no check enforces. No rule file, skill or other doc.

   A file that mixes both kinds is replaced, not removed: write its smaller version under
   `$WORK/minimal/` and name it in `replace`.
4. Ask which model the runs use and which model judges, unless the request named them. Write
   `$WORK/prereg.json` (omit `revert`, `artifacts` and `excluded` when unused). Every
   inventory path is in `text`, or matches a glob in `excluded`:

   ```json
   {
     "agent_model": "<model the runs use>",
     "judge_model": "<a different model>",
     "replicates": 3,
     "margin": 2,
     "probe_points": 5,
     "judge_points": 5,
     "text": ["<every confirmed inventory path>"],
     "excluded": ["<glob the user dropped in phase 1>"],
     "conditions": {
       "A": {"remove": [], "replace": {}},
       "B": {"remove": ["<path>"], "replace": {}},
       "C": {"remove": ["<path>"], "replace": {"AGENTS.md": "minimal/AGENTS.md"}}
     },
     "tasks": [{
       "id": "t1",
       "prompt_file": "tasks/t1.md",
       "revert": "<sha>",
       "rubric": [{"criterion": "<decidable from the diff>", "points": 3},
                  {"criterion": "<second criterion>", "points": 2}],
       "probes": [{"id": "tests", "cmd": "<test command>"},
                  {"id": "edge-empty", "cmd": "<stress command>"}],
       "artifacts": ["<glob of built files the judge should see>"]
     }]
   }
   ```

   This is the prune rule: drop the larger text set unless its score beats the next smaller
   surviving set by at least `margin` points. The default is 2 of 10. B is compared with C, then A
   with the survivor. `"replicates": 4` costs one run per cell more and keeps the verdict when
   one run per cell has to be excluded (Run item 3); with 3, one exclusion makes it insufficient.
5. Run `$S conditions --work "$WORK" --check`. It validates the registration and builds nothing.
   Fix what it refuses: text bytes must shrink A > B > C, each rubric must sum to
   `judge_points`, every condition may change paths in `text` only, and C keeps root
   instruction files only. If the text is too small to form three shrinking sets, stop:
   `PARTIAL — ablation not run (text too small)`.
6. Show the rule, the condition table, both model names, the launch command (Run item 2), and the
   run count:
   tasks × 3 conditions × replicates agent runs, plus one judge pass per task. Take one explicit
   yes. Without it, stop: `PARTIAL — ablation declined`.
7. After the yes, never edit `prereg.json` or a file under `tasks/`, `minimal/` or `probes/`.
   `conditions` records one hash over them; `probe` and `score` refuse a changed registration.

## Run

1. Run `$S conditions --work "$WORK"`. It validates again, records the hash, and builds one single-commit repository per run with no history, no remote and no condition name.
   `$WORK/runs.tsv` lists `id`, `task`, `repo`, `prompt`, `transcript` for each.
   It then runs every probe on one untouched copy per task and condition, writes
   `$WORK/baseline.json` and removes those copies. A probe that passes on one condition's copy
   and fails on another's is printed as a warning: its failures there come from the condition, not
   the agent. No agent has run yet, so rescope it now (Register item 2) by registering again in a
   new `$WORK`. Otherwise the scorecard lists it under *Condition-induced probe failures* and
   leaves those failures out of *Recurring failures*; run totals still count it, as registered.
   A probe that fails on every condition's copy is expected for a task not yet done, so it is a
   note, not a warning: it names the first output line that mentions an error, else the last line,
   and `baseline.json` keeps it under `fails_everywhere`. If that line is a compiler, import or
   setup error and not a failed assertion, no run can pass the probe for the task's reason, so
   rescope it the same way.
2. Launch every row of `runs.tsv` as a fresh process with its `repo` as the working directory, at
   most 3 at a time. For Claude Code:

   ```bash
   (cd "$repo" && env -u CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT claude -p "$(cat "$prompt")" \
     --model "<agent_model>" --setting-sources project --strict-mcp-config \
     --permission-mode acceptEdits --allowedTools "Bash(<test command> *)" \
     --output-format stream-json --verbose --no-session-persistence \
     < /dev/null > "$transcript")
   ```

   `<test command>` is the runner prefix, for example `Bash(python3 -m unittest *)`. Never add a
   flag that skips permission checks unless the user typed it. An agent that chains
   commands on one line is refused once and retries; that cost is the same in every condition.
3. Run `$S opens --work "$WORK"`. It lists what each run opened and acts on its exit code:
   - **Exit 1**: the named runs leaked or did not finish. A leak is a read of the original
     repository, of `$WORK` outside the run's own copy, of user-level skills or rules, or a fetch
     of the repository's remote. Relative paths in a shell command resolve against the Bash
     working directory, which a `cd` moves for later commands and calls, so `cd docs` then
     `cat ../README.md` stays inside the copy and counts as an open, while `cd ~` then
     `cat .claude/CLAUDE.md` is a leak. A `cd` it cannot follow
     (`cd -`, `cd $VAR`, one inside `( )`, `$( )` or a heredoc, or into a missing directory)
     keeps the last known directory, so a `..` flag after one may be a false positive: read the
     command in the transcript before relaunching. For each run, run `$S conditions --work "$WORK" --reset <id>` and
     launch it again, at most twice. If it still fails, run `$S opens --work "$WORK" --exclude
     <id>`. An exclusion leaves its condition under 3 valid runs unless `replicates` is above 3.
   - **Exit 3**: the transcripts are not Claude Code stream-json, so the leak audit could not
     run. Stop: `Unverified: leak audit — transcript format not supported`. Delete no agent text on
     these runs and end PARTIAL.
   - **Exit 0**: every run is cleared. Keep the printed table for the report.
4. Run `$S probe --work "$WORK"`. If it exits 1, a run removed its base commit and cannot be
   graded: reset or exclude it as in item 3. Then run `$S blind --work "$WORK"`.
5. Start the judge on `judge_model` as a fresh process or subagent whose only input is
   `$WORK/blind/<task>/`: `TASK.md` (the request and the rubric) and one directory per attempt. It
   writes `score.json` in each. Never show it `key.json`, `manifest.json`, `runs/`, a transcript,
   or this conversation. For Claude Code:

   ```bash
   (cd "$WORK/blind/<task>" && env -u CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT claude -p \
     "Read TASK.md and follow it for every attempt directory here." --model "<judge_model>" \
     --setting-sources project --strict-mcp-config --restricted \
     --permission-mode acceptEdits --no-session-persistence \
     --output-format stream-json --verbose < /dev/null > "$WORK/judge-<task>.jsonl")
   ```

   `--restricted` confines its file tools to that directory, so it cannot reach the key. The
   saved transcript shows what it read.

When item 5 is done, continue with SKILL.md Phase 4. Claude Code may leave an empty project
directory per run under its config directory: list their paths with `$WORK` when offering cleanup, and
say that they are empty and stay until the user says yes.

## Clean-up

Run it at the end of every mode that created `$WORK`, once no agent run is still going: just
before the report, and on every `BLOCKED`, declined or stopped end. The one exception is a stop the
user will resume, because `opens`, `probe`, `blind` and `--reset` need the copies: then keep
everything and report the path and `du -sh "$WORK"`. When the preflight moved `$WORK` or a task was
registered again in a new one, do items 1 to 3 for each `$WORK` this run created.

1. Check the target. Its real path must be a direct child of its base, so `..`, a nested path and
   a symlink all fail. If this prints anything but `ok`, delete nothing and report it:

   ```bash
   base="<the base directory of this work dir>"; WORK="<the work dir this run created>"
   [ -n "$WORK" ] && b="$(cd "$base" && pwd -P)" && real="$(cd "$WORK" && pwd -P)" &&
     [ "$real" = "$b/$(basename "$WORK")" ] && echo ok
   ```

2. Delete the repository copies and the preflight copy. They are this run's own scratch, reach
   gigabytes, and nothing reads them after `blind`, so this needs no yes. When agent runs were
   launched but `blind` did not finish (exit 3, a stop during Run), the copies hold the only
   output of those runs: leave out the `find` line, report their size, and offer them under `Next:`.

   ```bash
   WORK="<the work dir checked in item 1>"
   du -sh "$WORK"
   find "$WORK/runs" -mindepth 2 -maxdepth 2 -type d -name repo -exec rm -rf -- {} +
   rm -rf -- "$WORK/preflight" "$WORK/baseline"
   du -sh "$WORK"
   ```

3. Keep the records: `ledger.tsv`, `prereg.json`, `tasks/`, `probes/`, transcripts, `blind/` and
   `scorecard.md` are the evidence behind the report. Report the path, the size left, that reason and
   the size freed, and offer `rm -rf "$WORK"` under `Next:` as its own confirmed step.
4. List the work directories of earlier runs that were idle for a day, and offer them under `Next:`
   with their sizes. Delete one only on the user's explicit yes to that path, after item 1:

   ```bash
   base="<the base directory>"
   stamp='[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'
   find "$base" -mindepth 1 -maxdepth 1 -type d -name "*-$stamp" -user "$(id -un)" | while IFS= read -r old; do
     [ -n "$(find "$old" -ctime -1 2>/dev/null | head -n 1)" ] || du -sh "$old"
   done
   ```

A denied or failed deletion is not tried another way: report the path and the size left.
