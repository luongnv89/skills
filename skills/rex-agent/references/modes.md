# Delegate, handoff, placement, and profile — rex-agent

Read this when the user asks to **delegate** a task to a new agent, to **hand off** the current agent's remaining work, to put a new agent somewhere other than the default column, or to start it on a different mcc profile.

## The two modes

| Mode | Who orchestrates afterwards | The new agent | The current agent afterwards |
|---|---|---|---|
| **delegate** | The current agent (root) | A worker: does one bounded task and reports back | Keeps working; waits for the result, verifies it, may send follow-ups |
| **handoff** | The new agent (successor) | Takes over the objective and every remaining task | Retired to read-only after `GO`; never closed without Rule 8 confirmation |

Pick **delegate** for "have another agent do X", "spin up a helper for the tests", or "delegate the docs". Pick **handoff** for "hand this off", "let a new agent finish the rest", "continue in a fresh agent", or when the Phase 8 context gate fires. If the request fits both ("start a new agent for the rest of this"), ask which one: delegate keeps you in charge, handoff gives the new agent your role.

## Delegate procedure

1. Define the worker's name, the task, and the deliverable the root will check (a file, a passing command, a diff). One task per worker.
2. Start it with Phase 2 (`launch_profile.py --start`), using the placement and profile the user named, or the defaults.
3. Send the first prompt through Phase 4. Begin with the worker preamble, then the task, then the **delegate contract**:

   ```text
   You are <name>, a worker in a Rex agent fleet. The orchestrator owns this session, its label, and its layout: do not rename the session or create, close, or type into other blocks.
   Task: <task>
   Deliverable: <what the orchestrator will check>
   When you finish, write a summary of what you changed and how you verified it to <result file>, then end your reply with one line: DELEGATE DONE <result file>. If you are blocked, end with: DELEGATE BLOCKED <reason>.
   ```

   Choose `<result file>` before prompting: an absolute path under root's own `$TMPDIR`, expanded (`$TMPDIR/rex-agent-<name>-<epoch>.md`), never inside the repository, so a reply that scrolls off the screen is still readable.
4. For a long task, give `prompt` a `--timeout` that fits and a shell timeout above it, or run the turn in the background and use `agent.py wait <block>` later. Keep working on your own tasks while it runs. Never prompt a working worker.
5. Read the result with `agent.py read --turn`, then the result file. If a HANDOFF happens while a delegate turn is in flight, list it in the brief's `delegates:` line so the successor waits for it with its own `agent.py wait`. **Verify the deliverable yourself** (run the test, read the diff); a worker's "done" is a claim, not evidence. Follow up through further Phase 4–5 cycles. Then delete the result file, or keep and name it, as `references/delivery-and-waiting.md` → _Temporary files_ says.
6. Report the outcome. Ask before closing the worker (Phase 7 teardown).

**Done when:** the worker's turn settled, its result file or reply was read, the root checked the deliverable itself, and the outcome (verified, failed, blocked, or timed out) is in the final report.

## Handoff procedure

Follow `references/context-succession.md` → _HANDOFF procedure_. It applies to both triggers: the context gate and a user request. Without a fleet, use the _Task handoff brief_ there instead of the fleet brief.

## Placement

`--place` on `launch_profile.py --start` chooses where the new agent goes. The default stays an equal-width column. Use another placement only when the user names one.

| User says | `--place` | Effect |
|---|---|---|
| nothing, "beside me", "in a column", "side by side" (no pane named) | `column` | Splits the rightmost column of root's window, then equalizes every column |
| "new tab", "own tab", "full width" | `tab` | A new window (tab) labelled `<name> · <title>` |
| "horizontal split", "split right/left" | `right` / `left` |
| "beside/next to <worker>" | `right` + `--anchor <worker>` | Splits that worker's pane side by side | Splits `--anchor` (default root) side by side, `--ratio` percent to the new pane |
| "vertical split", "stacked", "below/above me" | `below` / `above` | Splits `--anchor` top/bottom |

Follow Rex's own layout words, which tmux's `-h`/`-v` share: a **horizontal** split lays panes side by side (`right`), a **vertical** split stacks them (`below`). A named direction ("below", "to the left") wins over either word. Name the direction you used in the report, so a user who meant the other one can say so.

- A directional split skips the column grid: no row check and no equalize. `--ratio` (1–99, default 50) is the new pane's share of the anchor.
- A stacked pane in root's window makes later `column` starts refuse, since equalizing would reshape it. After a stacked split, place later workers with `tab` or a directional split, or ask.
- `--anchor` takes a worker name or full block ID and resolves it exactly, like `agent.py get`.
- `agent.py fleet` lists root's window plus the workers this root started in other tabs (stamped `REX_AGENT_FLEET=<root block>`), so tab workers stay visible without `--all`. Another orchestrator's workers stay out; a HANDOFF successor uses `--all` for tab workers its predecessor started.

## Tab naming

A tab's label is what the human scans in Rex's tab bar, so it names the agent and its job: `<name> · <title>`, one line, at most 40 characters, cut with `…`.

- Always pass `--title` with a tab start: 2–4 lowercase words naming the task, not the agent (`--title "auth tests"` gives `tests · auth tests`). A tab start without one warns, and `--title` with any other placement is a usage error.
- A handoff successor's title names the objective: `main-g2 · finish release`.
- The block label stays the bare `<name>`, so `agent.py` keeps resolving it exactly. Only the tab carries the title.
- Rename a tab later with `rex window rename <window_id> "<name> · <new title>"` when the task changes.

## Profile: which account the new agent runs on

A claude worker inherits the main agent's Claude config directory (`CLAUDE_CONFIG_DIR`, read from root's process environment): the same mcc profile, account, settings, skills, and memory. The summary shows it as `config mcc:<name> (root env)`. Before this, a worker started from Rex's login environment and silently ran on the default `~/.claude` account.

- `--mcc-profile NAME` starts the worker on an mcc profile the user named, through that profile's own launcher (`mcc list` names them; `default` is `~/.claude`). It applies to claude workers only.
- Pass it only when the user names the profile for this agent. **Never choose a profile yourself**, and never switch accounts because one is near its usage limit: mcc warns that using several accounts to get around usage limits can violate Anthropic's terms. Relay the `mcc:` notice the summary prints, word for word, before the start.
- Other kinds keep their own profile mechanisms as native flags after `--` (codex `--profile`).
- Saved agent profiles from the `agent-profile` skill are for headless one-shot runs. Map one by hand to `--kind`, `--model`, `--thinking`, and `--mcc-profile` when the user asks.
