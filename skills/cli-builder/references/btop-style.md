# btop-Inspired Styling — cli-builder

Every CLI this skill builds takes its look from [btop](https://github.com/aristocratos/btop) (Apache-2.0): rounded boxes with the title set into the border, gradient meters, braille graphs, and colors named by role in one theme. The values below come from btop's default theme and drawing code (`src/btop_theme.cpp`, `src/btop_draw.cpp`). Reuse the look and these tables; never copy btop's C++.

**Borrow the look, not the runtime.** A CLI built here prints its output and exits. It opens no alternate screen, runs no key or mouse loop, and never moves the cursor up to redraw earlier lines. A repeating view (`--watch`) appends one line per sample. If the user asks for a live, refreshing btop-like screen, say in Step 1 that it is a TUI, which this skill does not build, and offer the append-only form.

Contents: 1. The design's Visual style section · 2. Four decisions per stream · 3. Theme roles · 4. Components (responsive layout first) · 5. Example · 6. Libraries · 7. Verify

## 1. The design's Visual style section

Write these six items in the Step 2 design document:

1. **Components per command** — which command prints a box, table, meter, sparkline, or status (section 4), and which prints only plain text.
2. **Theme** — the roles in section 3, plus any change the user asks for.
3. **Fallbacks** — plain output for pipes and machine formats, no color for `NO_COLOR` and `--no-color`, ASCII glyphs outside a UTF-8 locale (section 2).
4. **Implementation** — the styling library or the zero-dependency module, plus the width function (section 6). A library is a new runtime dependency, so name it here for approval.
5. **Mockup** — one command's styled output, drawn like section 5.
6. **Responsive layout** — the width tiers that apply (section 4, rules 1-4), each table's column priority (1 = never hidden; the record's name and status are priority 1), and a second mockup of the same command at 40 columns (section 4, *Responsive layout*). Many people run a terminal on a phone, where portrait mode often leaves fewer than 60 columns.

If the user explicitly declines the btop style, in the request or at design approval, replace the six items with `Visual style: <the style the user chose> — btop style declined by the user`. Keep section 2's plain-output rules and section 7's tests 1-3, 8 and 11. When the chosen style still lays out a table or columns on a terminal, apply the width decision (section 2, D) and *Responsive layout* (section 4) to it, with no frame or divider at any width (rule 4), and keep test 9. In every case, pass the width to the parser's help (section 4, *Help text*) and keep the `--help` check of test 10 with its `Uncertainty:` line. Skip tests 4-7 and the rest of test 10, the forced demos, and the other `Uncertainty:` lines of section 7.

## 2. Four decisions per stream

Make these decisions in the style module, right after argument parsing, so `--no-color` and the command's `--format` are known; decide the width (D) before parsing, so help can use it (section 4). Make them separately for stdout and for stderr, because stdout can be piped while stderr is still a terminal. Commands read the result; they never test the terminal themselves.

**A. Styled or plain.** The stream is plain when any of these is true; otherwise it is styled:

- The stream is stdout, and the command prints a machine format (`--format json`, `csv`, or any other format a program parses). This rule wins over `FORCE_COLOR`. It does not apply to stderr.
- `TERM` is `dumb`.
- The stream is not a TTY, and `FORCE_COLOR` is unset, empty, or `0`.

Plain output carries the same records and fields as styled output: one record per line, fields separated by one tab, no header row, and no frames, meters, graphs, truncation, or escape codes.

**User-supplied text** (file, folder, and service names, messages, any value the CLI did not write itself). In styled and plain output, replace each control character (U+0000-001F, U+007F, U+0080-009F) with a visible escape: `\t`, `\n`, and `\xNN` for the rest (ESC prints as `\x1b`). In plain output, also escape a backslash as `\\`, so each record stays one line with the same fields. Machine formats such as JSON use their own encoding.

**B. Color tier** (styled streams only). Apply the first rule that matches:

1. `--no-color` is given, or `NO_COLOR` is set to a non-empty value → **none**: no escape sequences at all, not even bold or faint. This rule wins over `FORCE_COLOR`.
2. `COLORTERM` is `truecolor` or `24bit` → **24-bit**.
3. `TERM` contains `256color` → **256**.
4. Otherwise → **16**.

When the stream is a Windows console, enable virtual-terminal processing before the first escape code, and use tier none if that fails. A stream that is not a console (a pipe or file styled through `FORCE_COLOR`) gets the escape codes as they are.

**C. Glyph set** (styled streams only). Use **Unicode** when the stream's encoding is UTF-8; otherwise use **ASCII**. In Python, read `sys.stdout.encoding` or `sys.stderr.encoding`. Elsewhere, read the first set variable of `LC_ALL`, `LC_CTYPE`, `LANG` and look for `UTF-8` or `utf8`; on Windows, treat a set `WT_SESSION` as UTF-8.

**D. Width** (styled streams only). Use `COLUMNS` when it holds only ASCII digits and is above 0; otherwise the stream's terminal size; otherwise 80. A width under 20 counts as 20. On a Windows console without virtual-terminal processing, use one column less, because a full-width line wraps there. Read the width when the command starts, and again before each line a `--watch` view appends, because a phone terminal changes width when it rotates. Width never changes plain output or a machine format: they print every field in full at any width.

Give every render function an explicit mode argument (styled or plain, color tier, glyph set, width), so tests can render each path without a terminal (section 7). Section 6 says how to pass the same decisions to a library.

## 3. Theme roles

One theme maps each role to the escape codes of the active color tier. Command code names a role (`title`, `accent`, and so on); it never contains an escape code or a hex value.

btop paints its own dark background. A CLI does not own the background, so the theme never sets a background color, and body text keeps the terminal's default color. Four btop colors fail on one background or the other: on a white terminal, `main_fg` `#cccccc` measures 1.6:1 and `title` `#eeeeee` 1.2:1; on a black terminal, `inactive_fg` `#404040` measures 2.0:1 and `div_line` `#303030` 1.6:1. The roles below replace those four with text attributes.

| Role | btop key | 24-bit | 16-color (btop TTY theme) | Use for |
|------|----------|--------|---------------------------|---------|
| `text` | `main_fg` | terminal default | terminal default | body text |
| `title` | `title` | bold | bold | box titles, table headers |
| `accent` | `hi_fg` | `#b54040` + bold | `91` + bold | flags and command names in help, key letters |
| `dim` | `inactive_fg` | faint (SGR 2) | faint (SGR 2) | units, hints, defaults, empty meter cells |
| `border` | `cpu_box`, `mem_box`, `net_box`, `proc_box` | `#556d59`, `#6c6c4b`, `#5c588d`, `#805252` | `32`, `33`, `35`, `31` | box lines and title notches: `cpu_box` by default, the others to tell up to four sections apart |
| `low` → `mid` → `high` | `cpu_start`, `cpu_mid`, `cpu_end` | `#77ca9b` → `#cbc06c` → `#dc4c4c` | `92` → `93` → `91` | meter and sparkline gradient; status symbols for ok, warning, error |

The `accent` and `border` colors read on both backgrounds: 3.2:1 or more on black and 5.4:1 or more on white. On a dark-gray (`#1e1e1e`) terminal `accent` drops to 3.0:1, which is why `accent` text is also bold.

**256 tier.** Convert each 24-bit value as btop does. If `round(r/11)`, `round(g/11)`, and `round(b/11)` are equal, use grey `232 + round(r/11)`. Otherwise use `16 + 36*round(r/51) + 6*round(g/51) + round(b/51)`.

**Rounding.** Every `round` in this file rounds half up, as btop's C++ does. Python's `round()` rounds half to even, so use `math.floor(x + 0.5)`.

**Gradient.** Build 101 steps (0-100): linear from `low` to `mid` over 0-50, and from `mid` to `high` over 50-100. In the 16 tier, use `low` for 0-33, `mid` for 34-66, and `high` for 67-100. On a white terminal `low` and `mid` measure about 2:1, so color never carries a value alone: every meter prints its number, and every status prints its word in the `text` role.

## 4. Components

Each component gives its Unicode form and its ASCII form. Draw the ASCII form when the glyph set is ASCII. Measure every width with the width function from section 6, never with string length.

**Responsive layout.** Fit every styled line within the width from section 2 (D), measured in cells. Never let the terminal wrap a line (below 20 columns it will; section 2, D): a wrapped table row breaks its frame and its columns apart. For each table, apply the first rule that matches. A box of `label  value` lines is one record: lay it out as in rule 3, or rule 4 under 30 columns.

1. **Table.** The table fits when every column shows and each meter has at least 10 cells. Draw it as a table with columns at least 2 cells apart; meters get 10 to 20 cells of the width left over, and spare space widens the gaps, up to 6 cells each; any space left stays blank at the right of the box.
2. **Fewer columns** (width 60 or more). Hide columns from the lowest priority up until the table fits, never a priority-1 column. After the box, print one line in the `dim` role that names the hidden columns and one way the design offers to see them: `hidden: mem · all fields: --format json` (ASCII: `; ` for ` · `), wrapped at word boundaries when it is wider than the width. If the table still does not fit with only priority-1 columns, use rule 3.
3. **Stacked** (width under 60, or rule 2 failed). Print one block per record, so no field is lost. The first line holds the priority-1 fields, two cells apart (aligned across records when every aligned first line fits); when they do not fit, put each on its own line, the later ones indented two cells; each other field follows in priority order on its own line, indented two cells, as `label  value`, with labels padded to the longest label. Divide records with `├───┤` (ASCII `+---+`). A meter takes the width left after its label and number, up to 20 cells; under 5 cells, print only the number. A value that does not fit wraps onto the next line, aligned with its first character, and a word longer than the line breaks at the width.
4. **No frame** (width under 30). Stack as in rule 3, but drop the box: the title on its own line in the `title` role, the records with no side lines or dividers, and the footer as the last line in the `dim` role.

Only titles, footers and `--watch` lines are ever shortened with `…`, so put a footer's most important count first; table values move or wrap instead.

- **Sparkline:** show the most recent samples that fit in the space left after its label and numbers; under 4 cells, print only the numbers.
- **`--watch` line:** keep it to the width by the same column priority, dropping the lowest-priority field first; if the priority-1 fields still do not fit, shorten the last one with `…`. It never stacks or wraps.
- **Errors and hints:** wrap at word boundaries, continuing under the text after `✗ error: ` or `hint: `.
- **Help text:** decide the stdout width before the parser runs and pass it to the parser's help wrapper: click `context_settings={"terminal_width": width}` (without it, click wraps to the terminal width but never below 50 columns); clap `Command::term_width(width)`, which needs the `wrap_help` feature (without it, clap reads the terminal size before `COLUMNS`). Never replace the parser's help generator to get narrower help; when it cannot wrap that far, list `help wider than the terminal below <N> columns` under `Uncertainty:`.

**Box with a title in the border.**

- Draw corners `╭ ╮ ╰ ╯` and lines `─ │` in the `border` role.
- Place the title after one `─`, between the notches `┐` and `┌`: `╭─┐deploy-tool status┌───╮`. Draw the title in the `title` role and the notches in the `border` role.
- Place an optional footer the same way on the bottom line, between `┘` and `└`: `╰─┘3 services · 2 up└───╯`.
- Divide sections inside a box with `├───┤`.
- Size the box to the width from section 2 (D). Shorten a title or footer that does not fit, ending it with `…` (`...` in ASCII). A table that does not fit follows *Responsive layout*.
- ASCII: corners `+`, lines `-` and `|`, notches `[` and `]`: `+-[deploy-tool status]---+`.

**Meter.** A row of `width` cells, then the value.

- Fill cell `i` (1 to `width`) when `value >= round(i * 100 / width)`, as btop does.
- Draw a filled cell as `■` in the gradient color at that cell's position, so a full meter runs `low` → `high` from left to right.
- Draw an empty cell as `■` in the `dim` role. When the color tier is none, draw it as `·` instead: without color, a filled `■` and an empty `■` look the same.
- Print the value after the meter, right-aligned: ` 72%`.
- ASCII: filled `#`, empty `.`.

**Sparkline** (a time series on one line). Each braille cell shows two samples: pair samples 1-2, 3-4, and so on, repeating the last sample when the count is odd. Scale each sample to a level from 0 to 4: `round(sample / max * 4)`, where `max` is the known ceiling (100 for percentages) or else the series maximum. Clamp the level to 0-4. When `max` is 0 (an all-zero series), every level is 0 and every cell uses the `low` color. Take the cell from btop's `braille_up` table below: the line is the first sample's level, and the position in that line (0-4) is the second sample's level.

```text
level 0: " ⢀⢠⢰⢸"
level 1: "⡀⣀⣠⣰⣸"
level 2: "⡄⣄⣤⣴⣼"
level 3: "⡆⣆⣦⣶⣾"
level 4: "⡇⣇⣧⣷⣿"
```

- Color each cell with the gradient at the larger of its two samples, as a share of `max` (capped at 100%; `low` when `max` is 0).
- Print the minimum, maximum, and last value after the sparkline. Some fonts lack braille (btop's README notes the same limit), so the numbers carry the data.
- ASCII: print only the three numbers.

**Table.**

- Draw the header row in the `title` role, with no rule under it, as in btop's process list.
- Right-align numbers. Draw units in the `dim` role.
- Put the table in a box when it is the command's main output.
- Give each column a priority in the design (section 1, item 6), so *Responsive layout* knows what to hide first.

**Status.** A symbol in the level color, then a word in the `text` role: `● up` (`low`), `▲ degraded` (`mid`), `✗ down` (`high`). ASCII: `+ up`, `! degraded`, `x down`.

**Help text.** Style `--help` only through a hook that the argument parser already provides, for example clap `Styles`, picocli `ColorScheme`, or typer's rich help. Use the `accent` role for flags and commands, and the `title` role for headings. Pass the color tier to that hook (section 6); if the hook cannot drop every escape code for tier none, leave `--help` plain. If the parser has no such hook, leave `--help` plain. Never replace the parser's help generator.

**Errors (stderr).** Print `✗ error:` in the `high` color and bold, then the message in `text`. On the next line, print `hint:` and the fix in the `dim` role. ASCII: `x error:`. Style the error only when stderr is styled (section 2).

**Progress (stderr).** Show progress only when stderr is a real TTY, whatever `FORCE_COLOR` says, and only for an operation that takes longer than 2 seconds. Draw one line and redraw it with `\r`: a meter when the total is known, otherwise the item count and elapsed time (`1,204 files · 3.1s`). Clear the line before the result prints.

## 5. Example: a status command

Styled, Unicode glyphs, color tier none, so empty meter cells show as `·`. At 58 columns the table fits (*Responsive layout*, rule 1). With color on, the border is `#556d59`, the title is bold, filled cells run green → yellow → red, and empty cells are faint `■`.

```text
╭─┐deploy-tool status┌───────────────────────────────────╮
│ service   state       cpu                          mem │
│ api       ● up        ■■■■■■■■■■■■■·····  72%  1.2 GiB │
│ worker    ● up        ■■■■■·············  31%  640 MiB │
│ cron      ✗ down      ··················   0%      0 B │
╰─┘3 services · 2 up└────────────────────────────────────╯
```

Styled, Unicode glyphs, 40 columns (a phone in portrait): the table does not fit, so each record stacks (rule 3).

```text
╭─┐deploy-tool status┌─────────────────╮
│ api     ● up                         │
│   cpu  ■■■■■■■■■■■■■■······  72%     │
│   mem  1.2 GiB                       │
├──────────────────────────────────────┤
│ worker  ● up                         │
│   cpu  ■■■■■■··············  31%     │
│   mem  640 MiB                       │
├──────────────────────────────────────┤
│ cron    ✗ down                       │
│   cpu  ····················   0%     │
│   mem  0 B                           │
╰─┘3 services · 2 up└──────────────────╯
```

Styled, Unicode glyphs, 24 columns: no frame (rule 4).

```text
deploy-tool status
api     ● up
  cpu  ■■■■■■■■····  72%
  mem  1.2 GiB
worker  ● up
  cpu  ■■■·········  31%
  mem  640 MiB
cron    ✗ down
  cpu  ············   0%
  mem  0 B
3 services · 2 up
```

Styled, ASCII glyphs:

```text
+-[deploy-tool status]-----------------------------------+
| service   state       cpu                          mem |
| api       + up        #############.....  72%  1.2 GiB |
| worker    + up        #####.............  31%  640 MiB |
| cron      x down      ..................   0%      0 B |
+-[3 services, 2 up]-------------------------------------+
```

Plain (piped stdout): the same records, tab-separated (`→` marks a tab here), no header.

```text
api→up→72%→1.2 GiB
worker→up→31%→640 MiB
cron→down→0%→0 B
```

## 6. Libraries

The argument parser still comes from `references/cli-libraries.md`. For styling, choose one of two implementations and name it in the design:

- **Zero-dependency module** — raw ANSI SGR codes plus sections 2-4, in one file.
- **Styling library** — from the table below.

Either way, the CLI needs a **width function** that counts terminal cells (CJK and emoji take two) whenever a box or table holds user-supplied text, box titles included. Name it in the design too. Pass the section 2 width to every library that sizes output itself, for example rich `Console(width=...)`; otherwise it measures the terminal on its own.

| Language | Styling library | Width function | Pass the section 2 decision with |
|----------|-----------------|----------------|----------------------------------|
| Python | rich | built in (`rich.cells.cell_len`) | `Console(force_terminal=..., color_system=None` or `"standard"`/`"256"`/`"truecolor")`; never `no_color`, which keeps bold and faint |
| JavaScript/TS | chalk (v5 is ESM-only; use chalk 4 in a CommonJS project) | string-width (v5+ is ESM-only; use v4 in CommonJS) | chalk 5: `new Chalk({level: 0-3})`; chalk 4: `new chalk.Instance({level: 0-3})`; one instance per stream |
| Go | lipgloss v1 | built in (`lipgloss.Width`) | one renderer per stream: `r := lipgloss.NewRenderer(w)`, then `r.SetColorProfile(...)`, and build styles with `r.NewStyle()` |
| Rust | anstream + anstyle | unicode-width | `AutoStream::new(stream, ColorChoice::Always` or `Never)` |
| Java/Kotlin | picocli `CommandLine.Help.Ansi` (16 colors only; use raw SGR for 256 and 24-bit) | JLine `AttributedString.columnLength` or a zero-width-aware helper | `Help.Ansi.ON` or `OFF` |
| Ruby | pastel (16 colors only; use raw SGR for 256 and 24-bit) | unicode-display_width | `Pastel.new(enabled: ...)` |

Libraries and parsers run their own terminal detection, and it can disagree with section 2: some ignore `FORCE_COLOR`, and some strip escape codes whenever the stream is not a TTY. Turn that detection off by passing the decision explicitly to every layer that writes output, including the parser (for example `click.echo(..., color=...)` and clap `Command::color(...)`).

In rich, pass every user-supplied string, titles included, as `rich.text.Text(value)`, so `[...]` is never parsed as markup and `:name:` is never replaced by an emoji (`rich.markup.escape` keeps that replacement), and create the Console with `highlight=False, emoji=False`.

None of these libraries draws the btop title notch (`┐title┌`) as a built-in border style. Build that top line in the style module.

## 7. Verify

Add these tests with the Phase 2 output-formatting tasks. Build each subprocess environment explicitly: remove `FORCE_COLOR`, `NO_COLOR`, `CLICOLOR_FORCE`, `COLORTERM`, `COLUMNS`, `LC_ALL`, and `LC_CTYPE`, set `TERM=xterm-256color` and `LANG=C.UTF-8`, then add the variables the test names. Test runners such as Jest export `FORCE_COLOR` to their workers.

1. Run a command that prints a box on a terminal, with stdout captured (not a TTY). Check that stdout contains no ESC byte (`0x1b`) and no `╭`.
2. Run a `--format json` command with `FORCE_COLOR=1`. Check that stdout parses as JSON and contains no ESC byte.
3. Run the box command with `FORCE_COLOR=1` and `NO_COLOR=1`. Check that stdout contains no ESC byte.
4. Run the box command with `FORCE_COLOR=1`. Check that stdout contains an ESC byte and `╭─┐`. This test fails when a library or parser strips the styling.
5. Call the renderer with an explicit mode: styled, 16 colors, Unicode. Check that the output contains `\x1b[` and `╭─┐`.
6. Call the renderer with the ASCII glyph set. Check that every character is below `0x80`.
7. Call the meter with value 50, width 10, and color tier none. Check that the output is 5 `■`, 5 `·`, and ` 50%`.
8. Render a record whose value contains an ESC byte and a tab, once plain and once styled with color tier none. Check that neither output contains a raw ESC byte and that the plain record keeps its field count.
9. Call the renderer of the widest table command (with no table, the widest box command) with an explicit mode at widths 80, 60, 40 and 24. Remove SGR sequences (`\x1b\[[0-9;]*m`), then check with the width function that no line is wider than the width. At 40 and 24, check that every field of every record appears. At 60, check that each hidden column is named in the `hidden:` line or its wrapped continuation.
10. Run the same command with `FORCE_COLOR=1` and `COLUMNS=40`. Remove SGR sequences and check that no stdout line is wider than 40 cells. Run `--help` the same way at `COLUMNS=40` and `COLUMNS=24`; where a line is wider, list `help wider than the terminal below <N> columns` under `Uncertainty:` instead of failing.
11. Run a piped (plain) command once with `COLUMNS=40` and once with `COLUMNS=200`. Check that stdout is identical.

Demo (SKILL.md Step 4, item 5), from Phase 2 on:

1. Run one approved example invocation plain, and show the output.
2. Run the same invocation with `env -u NO_COLOR TERM=xterm-256color FORCE_COLOR=1`, and show the output. The chat can print its escape codes raw. If the output contains no ESC byte, the demo fails (SKILL.md Step 4, item 3).
3. Run item 2's invocation again with `COLUMNS=40` added, and show the narrow layout.
4. If `script` is available, run the same invocation once under a pseudo-terminal, to exercise the real TTY path: `script -q /dev/null <cmd>` on macOS, `script -qc "<cmd>" /dev/null` on Linux.

No one has yet seen the styled output the way a user sees it in their terminal. Under `Uncertainty:`, list `styled output not viewed in a real terminal` until the user confirms they ran the tool in one. List `light-background terminal not tried` until someone tries one, and `narrow layout not viewed on a phone terminal` until the user confirms they ran the tool on one.
