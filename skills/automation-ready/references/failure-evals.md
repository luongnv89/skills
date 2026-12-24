# Failure evals

The failures lens of `history-audit.md`. It turns failures that keep coming back in real sessions into small evals, proves that each one still fails, then edits the instructions, skills or tools until it passes. The rules of `history-audit.md` apply.

## 1. Pick the failures

Start from `RECURRING FAILURES` in the summary, then read the transcripts around them for failures the tools do not flag: the user corrected the agent, the agent redid the same work, it reported success wrongly.

A failure becomes a case only when all of these hold:

- It happened in 2 or more sessions, or 3 or more times.
- The agent could have avoided it with better instructions, a better skill or a better tool. A network outage or a declined permission is not a case.
- A command can decide pass or fail, from files or from the commands the run used.

Show the list (failure, times seen, proposed check) and ask which to build. Aim for 5 to 10 cases.

## 2. Build the eval folder

Ask where it goes. The default is `evals/agent-failures/` in the repository.

```
evals/agent-failures/
  context/            editable copy of what the agent loads: AGENTS.md, CLAUDE.md, .claude/skills, .claude/settings.json, helper scripts
  cases/<id>/prompt.md   the request, rewritten: no names, paths or text from the real session
  cases/<id>/setup.sh    puts the copy into the state that led to the failure (optional)
  cases/<id>/check.sh    exits 0 on the right outcome; prints one line that says why it failed
  results.tsv         date, label, case, run, pass or fail, seconds
```

- `check.sh` gets the transcript path as its first argument and runs inside the copy.
- Test each check both ways before any agent runs: it fails on the untouched copy, and passes on a copy where you made the right change by hand.
- Mark about one case in four `holdout` (an empty file named `holdout` in the case folder). Never read its results while editing `context/`.

## 3. Run it

Each run starts Claude Code directly, on the user's own login. State the cost first and wait for a yes: cases × runs, the model, and at most 3 at a time. Take the copies' base outside the system temp directory, because Claude Code skips project instructions there.

```bash
evals="$PWD/evals/agent-failures"; label="<baseline or change name>"; case_id="<id>"; run=1; model="<model>"
base="$HOME/.cache/automation-ready-evals/$(basename "$PWD")"; copy="$base/$label-$case_id-$run"
mkdir -p "$base" && git clone --quiet --no-hardlinks . "$copy" && git -C "$copy" remote remove origin
rm -rf -- "$copy/evals/agent-failures" && cp -R "$evals/context/." "$copy/"
[ ! -f "$evals/cases/$case_id/setup.sh" ] || (cd "$copy" && bash "$evals/cases/$case_id/setup.sh")
start=$(date +%s)
(cd "$copy" && env -u CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT claude -p "$(cat "$evals/cases/$case_id/prompt.md")" \
  --model "$model" --setting-sources project --strict-mcp-config --permission-mode acceptEdits \
  --output-format stream-json --verbose --no-session-persistence < /dev/null > "$copy.jsonl")
(cd "$copy" && bash "$evals/cases/$case_id/check.sh" "$copy.jsonl") && verdict=pass || verdict=fail
printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date +%F)" "$label" "$case_id" "$run" "$verdict" "$(($(date +%s) - start))" >> "$evals/results.tsv"
```

A case that needs a shell command gets it by name, such as `--allowedTools "Bash(npm test *)"`. Never add a flag that skips permission checks.

## 4. Confirm the failures

Run every case 3 times with `context/` unchanged and the label `baseline`. A case that fails in 2 or 3 of its runs is reproduced. Otherwise fix its setup once and run it again. If it still passes, drop it and report it as `not reproduced`: an eval that does not fail proves nothing.

The baseline score is the share of runs that passed. Show it and ask before changing anything.

## 5. Improve

1. Take the failure with the most failing runs. Change one thing in `context/`: a rule, a skill's text, a tool's output or a command.
2. Run the cases 3 times under a new label. Keep the change only when the score rises and no passing case starts to fail. Otherwise restore `context/`.
3. Prefer a tool or a hook that makes the failure impossible over another sentence in `AGENTS.md`. Every sentence is read in every session.
4. Never edit a `check.sh`, a prompt or the `holdout` marks after the baseline. A wrong check means a new baseline.
5. Stop when every case passes, after 2 rounds in a row without a gain, or when the approved run count is used up.
6. Run the holdout cases once at the end. If they did not improve, say that the change may fit only the cases it was tuned on.

Then show the diff between `context/` and the repository's real files, and apply it only on a yes. Changes to a skill installed from elsewhere belong in its own source: name them, do not edit the installed copy.

## 6. Clean up

The copies hold the repository's source. At every end, delete the ones this run made and report the size freed. The eval folder and `results.tsv` stay.

```bash
base="$HOME/.cache/automation-ready-evals/<repository name>"
du -sh "$base"; find "$base" -mindepth 1 -maxdepth 1 -name '<label>-*' -exec rm -rf -- {} +
```

Run it once per label. Anything else in that folder belongs to an earlier run: list it with its size and delete it only on a yes. A denied deletion is not tried another way.
