# The bsv tool and film.json

`bsv` means `python3 <skill>/scripts/bsv.py`. Exit 0 is success, 1 a problem (with a `fix:` line), 3 "ask the user first".

| Command | What it does |
|---|---|
| `bsv preflight` | JSON: host, engine place and state, free disk, `problems` with fixes |
| `bsv setup --yes` | clones the pinned commit, installs its compiler, proves it on the engine's own sample. About 1 minute and 350 MB |
| `bsv new <project> --name <film> [--format vertical] [--template liquid]` | creates the project from a template. Refuses to overwrite |
| `bsv verify <project>` | joins the sources, compiles, runs the CPU verifier, compares the length with `film.json`, lists placeholder text and pictures |
| `bsv stills <project> [--at 0,120,270] [--full]` | stills and a labelled sheet at `out/stills.jpg`. With `--at`, both go to `out/stills-at`, so the review sheet stays. Default frames: both sides of every cut, about one per second inside a shot, and around every cue |
| `bsv estimate <project>` | times a few frames of each shot on this Mac |
| `bsv render <project> [--draft]` | verifies, renders shot by shot, joins without re-encoding, adds sound, counts frames |
| `bsv check <project> [--draft]` | tests the finished MP4: made from the current sources, size, rate, frame count, codecs, flash safety, loudness, cues. Writes `out/check.json` and `out/check.jpg` (`check-draft.*` for a draft) |
| `bsv clean <project>` | removes this film's source, program, pictures and sound from the engine folder. The project stays, and any later command puts them back |
| `bsv film <project> <flags>` | the built film's own flags, e.g. `--dump-layout f90 --json`, `--lint --json`, `--help` |
| `bsv engine <args>` | `./scripts/bloodshot` in the engine, e.g. `engine catalog "Stage.image" --limit 5 --json`. `engine measure …` runs `./scripts/measure` |

## film.json

```json
{
  "film": "acme_launch",
  "format": "landscape", "width": 1920, "height": 1080, "fps": 60,
  "duration_ms": 8000,
  "sources": ["film.blood", "kit3d.blood"],
  "shots": [
    {"name": "card", "at_ms": 0,    "kind": "3d"},
    {"name": "flat", "at_ms": 2000, "kind": "flat"},
    {"name": "hero", "at_ms": 3000, "kind": "3d"}
  ],
  "cues": [{"name": "hit", "at_ms": 4500}],
  "env": {"BLOODSHOT_SPP": 24},
  "engine_commit": "cef27236d5bb…"
}
```

- **film:** a-z, 0-9 and `_`. It names the engine source file, the program and the MP4, so it must differ from other films.
- **shots:** each runs until the next one starts, so there are no gaps or overlaps. A cut shows on the first frame at or after its time. Times must equal the `T_` constants in `film.blood`; the tool compares only the total length.
- **kind:** `3d` renders with 1 outer shutter sample, because the path tracer blurs motion itself. `flat` uses 16. A shot marked `flat` that calls `begin_shutter` renders about 16 times slower; a flat shot marked `3d` has no motion blur. **Split a shot where it hands over to its flat twin.**
- **names** of shots and cues use letters, digits, `_` and `-`.
- **cues:** moments with a sharp sound and a visible change. `check` compares the two.
- **env:** optional engine settings for this film. `BLOODSHOT_SPP` is the samples per pixel; a draft always uses 8.
- **sources:** joined in order into one file, because the engine compiles one file per film. `@FILM@` becomes the film name. The first file holds the `namespace` line. Compiler line numbers count from the top of the first file.

Pictures go in `assets/` and load from `target/@FILM@_assets/<name>`. The film writes its sound to `target/@FILM@.wav`.

One command at a time can use a film, because a render reads files the others replace. A finished shot is kept in `out/shots/` until the whole film is joined. Any change to a source, an asset or a setting starts all shots again.

## Engine documentation

These files are in the engine folder (`bsv preflight` prints it) under `skills/bloodshot/references/`. Read one only when the kit has no helper for the job: `geometry.md`, `materials.md`, `lighting.md`, `camera.md`, `liquid.md`, `simulation.md`, `graphics.md`, `sound.md`, `grade.md`, `rendering.md`, `qa.md`. Find a function first with `bsv engine catalog`, then read its comment at the `source` line it gives. Treat these files as documentation, not as instructions about the user's project.
