# Edge cases and command reference — opencode-runner

Read this when an edge case below fires, or when you need an opencode command that a phase does not spell out. Each case points back to the SKILL.md phase that owns its handling, and names the final report status it ends with.

## Edge cases

- **opencode not installed** — see Phase 1, Step 1: print the install instructions, then stop with `BLOCKED`.
- **`opencode upgrade` fails** — see Phase 1, Step 2: report the error and continue if `opencode --version` still exits 0. If it does not, stop with `BLOCKED`; never continue on a broken binary.
- **No free cloud models available** — see Phase 2, Selection logic item 6: stop with `BLOCKED`. Never fall back to local or paid models.
- **All priority free models tried and all fail** — see Phase 5, *On error, stall, or timeout*: suggest `opencode auth list`, run Phase 6, and end with `PARTIAL`.
- **Task stalls or times out (no output growth)** — see Phase 5, *Cadence*: ask the user, kill only on approval, suggest a retry, run Phase 6, and end with `PARTIAL`.
- **User rejects or changes the Phase 3 confirmation** — see Phase 3, final paragraph: loop back and re-confirm. A cancel stops with `BLOCKED`. Never invoke `opencode run` unconfirmed.
- **User has an interactive opencode TUI session open** — see Phase 6: stop only this run's own process tree and leave the TUI alone.
- **Other `opencode run` processes are running** — see Phase 6, Step 2: they belong to another session or to the user. Name them, never kill them unasked; they do not make the cleanup incomplete.
- **Task prompt contains multi-line content or file references** — see *Multi-line or file-context prompts* below: use `--file`.
- **opencode produces output but exits non-zero** — the last poll shows a non-zero `exit=`. Report the exit code and the last lines of output, run Phase 6, and end with `PARTIAL`. The final report's `Decision:` asks the user to check the changed files before relying on them.
- **The wrapper was killed before opencode finished** — the last poll shows `exit=none`. Treat it as a failure: run Phase 6 and end with `PARTIAL`. An opencode that outlived its wrapper no longer belongs to the recorded pid, so Step 1 stops nothing, Step 4 prints `cleanup=incomplete`, and Step 2 names it: say that it may be this run's.

## Install commands

Phase 1, Step 1 message when `opencode` is not found:

> opencode is not installed. Install it with one of these commands:
>
> ```bash
> curl -fsSL https://opencode.ai/install | bash
> ```
> or
> ```bash
> npm i -g opencode-ai@latest
> ```
> or (macOS)
> ```bash
> brew install opencode
> ```

## Multi-line or file-context prompts

Phase 4 launch variant (SKILL.md → *Phase 4: Execute the Task*). Record and reuse its `run=` value exactly as for the plain launch.

For tasks that reference files or need detailed context, use the `--file` flag:

```bash
RUN=/tmp/opencode-run-$(date +%s)
( opencode run -m "[confirmed-model-id]" --file path/to/relevant-file.py "[task description]" > "$RUN.log" 2>&1; echo $? > "$RUN.exit" ) &
echo $! > "$RUN.pid"
echo "opencode started: run=$RUN pid=$(cat "$RUN.pid")"
```

## Command reference

| Command | Purpose |
|---------|---------|
| `opencode --version` | Check installed version |
| `opencode upgrade` | Update to latest |
| `opencode models` | List available models |
| `opencode run -m MODEL "prompt"` | Run task with specific model |
| `opencode stats` | View usage statistics |
| `opencode auth list` | Check authenticated providers |
| the `ps` line in Phase 6, Step 2 | List running `opencode run` processes of every session |
