# Win hunt: look beyond the profile

Part of Task 1 (Speed). A profile shows where the benchmarked scenarios spend time. It does not show the query that only a large account makes slow, or the job that runs for nobody. Run the hunt when the profile's hotspots are done and the target is missed, or when the user asked for a win hunt or lower cost. It comes before the *what would it take* pass.

Start from this assumption: **a 10x win is still hidden in the runtime, and the job is to find it.** It is a way to search, not a fact. Never tell the user or a worker that someone has seen such a win. An honest "not found after N rounds" is a valid result.

## One round

1. **Hunt.** Send read-only workers, one per area that applies. Without an Agent tool, go through the areas yourself.

   | Area | Look for |
   |---|---|
   | Startup | work done at import or boot that few runs need; config or schema parsed again |
   | Database | a query per row, the same query repeated in one request, columns or rows fetched and dropped, a missing index |
   | Network and payload | calls in sequence that could be batched, large responses, no compression or conditional request |
   | Rendering | repeated renders, layout work in loops, assets loaded before they are needed |
   | Memory | whole files or tables loaded, growing caches, copies in hot loops |
   | Background work | jobs that run when nothing changed, polling, work repeated by several workers |
   | Logs and telemetry | messages built and then dropped by level, one write per item |

   Each worker returns candidates only: `path:line`, today's measured number, the input that shows it, the lever, and the expected gain. **No number, no candidate.**
2. **Refute.** Give each candidate to a different read-only worker whose task is to prove it wrong: the path is cold, the number came from a debug build, a cache already covers it, the change alters output. Only survivors go on.
3. **Build** each survivor through the change loop, largest expected gain first, under the rules and levers of `speed.md`.
4. **Test the bad conditions** the change touches: a very large account or input, a slow or dropped connection, a cold cache, two callers at once, low memory. Compare with the original code under the same condition. A win that makes one of these worse is discarded.

Log every candidate in `RUN_DIR/ambition-speed.md` as built, refuted (with the reason) or proposed.

**Stop** after two rounds in a row in which nothing survived step 2, or when the user's time limit is reached. Start each new round with a fresh worker and a question the last round did not ask, such as "how else could this path make fewer database trips?".

## Waste that costs money

When the user asks to cut cost, or gives a bill, rank candidates by money as well as time: calls to paid services, database reads, data sent out, log volume, scheduled jobs. Read prices and usage only from what the user provides or a tool they already logged in to. If neither exists, ask once, then rank by count (queries, bytes, runs) and say that the money is unknown.

## Proposals the run never applies

Some wins change something a caller can observe, so the hard rules forbid them here: a smaller response, fewer log lines, a job that runs less often, a cache that may serve old data. So does anything that touches billing, authentication, migrations or deleting data. List each one in Blockers as `[real]`, with its measured gain and "Proposal: needs your decision". Do not build it.

## One pull request per win

The default is one work branch that is never pushed. If the user asks for pull requests, the gate shows `Deliver: one pull request per win`, and "go" approves pushing those branches and nothing else. After Step 6 passes and before the sweep, for each committed win:

1. Create `optimize/win-<slug>` from the default branch, in a worktree under RUN_DIR, and cherry-pick the win's commits. If they conflict or depend on another win, put both in one pull request and say so.
2. Run the test command of record and the win's benchmark there. A win that does not hold alone stays on the work branch.
3. Push it and open a pull request whose description opens with `10WH (10x Win Hunt)`, then before → after, the conditions tested and the risk (high, medium or low, with the reason).
4. Watch its checks. Fix a failure the change caused. Lower the risk where a test or a smaller change can.

Rank the pull requests in the final report, largest gain with the lowest risk first. Never merge one: that is the user's decision.
