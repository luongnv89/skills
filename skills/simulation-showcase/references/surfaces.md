# Surfaces

What the stage shows for each kind of product, how to capture it, and how to rebuild it in HTML. Read *Capture safely*, then only the section for your surface.

Contents: [Choose the surface](#choose-the-surface) · [Capture safely](#capture-safely) · [Stage label](#stage-label) · [Terminal](#terminal) · [App screen](#app-screen) · [API](#api) · [Library](#library) · [Something else](#something-else)

## Choose the surface

Show the place where the user feels the problem and sees it solved, not the place where your product is easiest to draw. The surface may change between beats: put `term` on the terminal scenes and `app` inside the others, and add `dark` to `<main>` only when most scenes are terminal or code.

| Product | `problem` | `start` | `use` | `solved` | Mode |
|---|---|---|---|---|---|
| CLI, daemon | Terminal | Terminal | Terminal | Terminal | `log` |
| Web, desktop or mobile app | The old tool or the wrong result | Open, sign up or run | App screen | App screen | `scenes` |
| API | The caller's bug or bad data | Key, client install | Request and response | The caller, fixed | `scenes` |
| Library, SDK, plugin | Failing output or test | Package install | Code change | Same command, passing | `log`, or `scenes` when an editor is shown |

`log` appends each scene under the last one, like a terminal. `scenes` replaces the last scene, like changing screens.

## Capture safely

Run the product, not your memory of it.

1. Make one throwaway **run folder** and note the path it prints. Later commands use that literal path. `home/` holds the install and the test data, `capture/` the raw output, `shots/` the screenshots of Step 6:

   ```bash
   run_dir="$(mktemp -d "${TMPDIR:-/tmp}/simulation-showcase.XXXXXX")" && mkdir "$run_dir/home" "$run_dir/capture" "$run_dir/shots" && echo "run_dir=$run_dir"
   ```

   For a tool that reads or writes the home folder, set `HOME` to `home/` for that command. Never run the story in the user's real accounts, repositories or data.
2. Replace outside services with local stand-ins: a bare git repository, a local server, a test database. Record the process id of each server you start. Where the real service's own message matters, quote it from that service's documentation and note the source.
3. Install the way a visitor would when that is safe in the throwaway folder. If installing needs system changes, `sudo` or a paid account, ask first, or take the output from the documentation.
4. Run all four beats in order, in one go. Save the raw output of each beat to a file in `capture/`.
5. If the story breaks, change the story. Never edit the output to fit it.
6. Read the capture for user names, paths, host names, emails and keys before you copy a line. Replace them with example values, the same value everywhere.

## Stage label

| What is behind the stage | Label |
|---|---|
| A capture of the whole story | `Simulated from a real run, shortened` |
| A capture for some beats, documents for others | `Simulated from a real run and the docs, shortened` |
| Only the documentation | `Simulated from the docs, not a real run` |

A beat with neither has a gap: ask the user for a recording, or leave that detail out. Do not fill it.

## Terminal

- Use `class="scene term"` and add `dark` to `<main>`. One `.cue` per printed line, so long output scrolls as it would.
- A command is a cue with the prompt as text and the command in `<span class="typed">`. An answer to a prompt works the same way: `Email: <span class="typed">ana@shop.example</span>`.
- Keep the tool's symbols and alignment. Color is yours, not a copy of the tool's: `bad` for the failure, `good` for the result that matters, `cut` for what you left out, nothing else.
- Lines wrap on a phone. Prefer captures under 80 columns; drop a wide table for the one row that matters.

## App screen

- Rebuild the real screen in HTML from the running app: same labels, order, layout and colors, only the parts this story needs. Text stays sharp on a phone, and people and crawlers without images can read it. Use a screenshot only for what HTML cannot show (a map, a photo editor), with full `alt` text and `width` and `height`.
- Wrap it in `<div class="app">`. Give each scene a `<p class="scene-title">` that says where the visitor is: *Shared spreadsheet*, *Slotboard, Tuesday*.
- Build controls from `<span>` and `<div>`. A real button inside the stage would take keyboard focus and do nothing.
- Show input with `.typed`. Show a press or a wait as a passing state that the next cue replaces:

```html
<p class="cue" data-wait="500" data-until="booked">Booking…</p>
<p class="cue good" data-wait="900" id="booked">Booked: Tuesday 15:30</p>
```

- Cues play in the order they stand in the HTML. When the app answers above the form (a message at the top of the page), make each state of the screen one cue: the whole `.app` block, with `data-until` naming the next state.
- A passing state is missing from the finished story and without JavaScript. Give it `data-hold` so people can read it, and when the story makes no sense without it, make it a scene of its own.
- Content that is on screen before anything happens is not a cue: write it straight into the scene.
- One change at a time. If two things change in the real app at once, put them in one cue.
- At 390px show the app's own narrow layout, not a shrunk desktop screen.

## API

- Show the caller's side in `problem` and `solved`: the wrong page, the failed job, the bad record. A status code alone moves nobody.
- In `use`, show the request, then the response. Keep the real field names and drop whole fields rather than renaming them; mark the cut with `…`.
- Never put a key on the stage: `Authorization: Bearer <your key>`.
- Style request and response as `term` scenes. Use a line per cue for the request and one cue for the response body, in a `<pre>`.

## Library

- `problem` and `solved` are the same command: a test run, a build, a script. `use` is the code change between them.
- Show the changed lines with their real file name, not the whole file. Type the new line with `.typed`, one cue per line.
- Take code from a file that ran in the capture.

## Something else

For hardware, a plugin inside another program or a data product, keep the four beats and pick the display the user looks at: the device's screen, the host program's panel, the report. The rules under *App screen* apply. If nothing about the product can be watched, say that this format does not fit and stop.
