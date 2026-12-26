#!/usr/bin/env python3
"""bsv: make 3D films with a pinned Bloodshot checkout.

A project folder holds film.json (shots, cues, sources), the .blood sources and assets/.
Every command that needs the engine joins the sources into one film inside the checkout.
Standard library only. Errors go to stderr and say how to fix them.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import platform
import re
import shutil
import signal
import subprocess  # nosec B404 - runs the pinned engine, git and ffmpeg with argument lists, never a shell
import sys
import tempfile
import time
from pathlib import Path
from typing import IO

REPO = "https://github.com/anomalyco/bloodshot"
COMMIT = "cef27236d5bba810024d2264f99949a661c5c776"
TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "template"
KINDS = {"3d": "1", "flat": "16"}  # outer shutter samples: traced shots blur in the camera
TOOLS = {
    "git": "xcode-select --install",
    "clang": "xcode-select --install",
    "ffmpeg": "brew install ffmpeg",
    "ffprobe": "brew install ffmpeg",
    "magick": "brew install imagemagick",
}
NOISE = ("ld: warning:",)
PLACEHOLDERS = ('"TODO hook line"', '"TODO name"', '"TODO one-line promise"', '"todo.example"')
PICTURE_HINT = "fine if the film holds still or goes dark there on purpose"
AUDIO_HINTS = {
    "hf_floor": "high frequencies jump in a quiet passage; whooshes and fades to silence cause it, so does a noisy recording",
}
FONT = "/System/Library/Fonts/Helvetica.ttc"


OWNER = "// bsv project: "
HELD: list[IO[str]] = []  # open lock files; the system lets go when this process and its children end


class Fail(Exception):
    """A problem with a known fix. The message says both."""

    def __init__(self, what: str, fix: str = "", code: int = 1):
        super().__init__(what)
        self.fix = fix
        self.code = code


def say(*parts: object) -> None:
    print(*parts, flush=True)


def warn(text: str) -> None:
    print(f"warning: {text}", file=sys.stderr, flush=True)


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Run and capture; stderr is merged and linker noise removed.

    The child inherits the film's lock, so a render that outlives a killed bsv still keeps others out.
    """
    merged = {**os.environ, **(env or {})}
    locks = tuple(handle.fileno() for handle in HELD)
    done = subprocess.run(  # nosec B603 - argument list, no shell
        cmd, cwd=cwd, env=merged, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, pass_fds=locks
    )
    done.stdout = "\n".join(x for x in done.stdout.splitlines() if not x.startswith(NOISE))
    return done


# ── Engine checkout ─────────────────────────────────────────────────────────


def engine_home() -> Path:
    if os.environ.get("BLOODSHOT_HOME"):
        return Path(os.environ["BLOODSHOT_HOME"]).expanduser().resolve()
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "bloodshot-video" / COMMIT[:12]


def engine_commit(home: Path) -> str:
    return run(["git", "-C", str(home), "rev-parse", "HEAD"]).stdout.strip()


def engine_state(home: Path) -> str:
    """'ready', 'missing', 'incomplete' or 'other <sha>'. Ready means its sample film passed here."""
    if not (home / "scripts" / "bloodshot").is_file():
        return "missing"
    head = engine_commit(home)
    if head != COMMIT:
        return f"other {head[:12]}"
    return "ready" if (home / "target" / "bsv-ready").is_file() else "incomplete"


def need_engine() -> Path:
    home = engine_home()
    state = engine_state(home)
    if state.startswith("other"):
        warn(f"{home} is at commit {state[6:]}, not the tested {COMMIT[:12]}; the templates may not compile")
    elif state != "ready":
        raise Fail(f"Bloodshot is {state} at {home}", "run: bsv.py setup")
    return home


def preflight_report() -> dict:
    problems = []
    host = f"{platform.system()} {platform.machine()}"
    if host != "Darwin arm64":
        problems.append(f"host is {host}: this skill is tested only on Apple Silicon Macs; use another Mac")
    elif int((platform.mac_ver()[0] or "0").split(".")[0]) < 15:
        problems.append(f"macOS {platform.mac_ver()[0]} is older than 15: update macOS")
    for tool, fix in TOOLS.items():
        if not shutil.which(tool):
            problems.append(f"{tool} is missing: {fix}")
    if platform.system() == "Darwin" and run(["xcode-select", "-p"]).returncode:
        problems.append("Xcode Command Line Tools are missing: xcode-select --install")
    home = engine_home()
    spot = next(p for p in [home, *home.parents] if p.exists())
    free = shutil.disk_usage(spot).free / 1e9
    if free < 5:
        problems.append(f"only {free:.1f} GB free at {spot}: free up at least 5 GB")
    return {"host": host, "engine": str(home), "engine_state": engine_state(home), "free_gb": round(free, 1), "problems": problems}


def cmd_preflight(_: argparse.Namespace) -> int:
    report = preflight_report()
    say(json.dumps(report, indent=2))
    return 1 if report["problems"] else 0


def cmd_setup(args: argparse.Namespace) -> int:
    report = preflight_report()
    if report["problems"]:
        raise Fail("this Mac is not ready:\n  " + "\n  ".join(report["problems"]), "fix each line, then run setup again")
    home = engine_home()
    state = report["engine_state"]
    if state == "ready":
        say(f"ready: {home} ({COMMIT[:12]})")
        return 0
    if state.startswith("other"):
        raise Fail(f"{home} holds commit {state[6:]}", "point BLOODSHOT_HOME at an empty folder")
    if not args.yes:
        raise Fail(
            f"setup needs a yes. It clones {REPO} at {COMMIT[:12]} into {home} (about 350 MB), "
            "then runs the project's own installer, which downloads a prebuilt compiler, checks its SHA-256 and runs it",
            "ask the user, then run: bsv.py setup --yes",
            code=3,
        )
    if state == "missing":
        ours = home / ".git" / "bsv-setup"  # left by a setup that stopped half way
        if home.exists() and (not home.is_dir() or any(home.iterdir())) and not ours.is_file():
            raise Fail(f"{home} is not empty and was not made by bsv setup", "point BLOODSHOT_HOME at an empty folder")
        home.mkdir(parents=True, exist_ok=True)
        for step in (["init", "-q"], ["fetch", "-q", "--depth", "1", REPO, COMMIT], ["checkout", "-q", "--detach", COMMIT]):
            done = run(["git", "-C", str(home), *step])
            if done.returncode:
                raise Fail(f"git {step[0]} failed: {done.stdout.strip()}", "check the network, then run setup again")
            ours.touch()
    for step in (["setup"], ["verify", "copper_relay"]):
        say("engine:", *step)
        done = run(["./scripts/bloodshot", *step], cwd=home)
        if done.returncode:
            raise Fail(f"bloodshot {step[0]} failed:\n{done.stdout[-1500:]}", f"read docs/setup.md in {home}")
    (home / "target" / "bsv-ready").touch()
    say(f"ready: {home} ({COMMIT[:12]})")
    return 0


# ── Project ─────────────────────────────────────────────────────────────────


def load(folder: str) -> tuple[Path, dict]:
    root = Path(folder).expanduser().resolve()
    path = root / "film.json"
    if not path.is_file():
        raise Fail(f"no film.json in {root}", "create a project with: bsv.py new <folder> --name <film>")
    try:
        film = json.loads(path.read_text(encoding="utf-8"))
        check_film(film)
    except (ValueError, KeyError, TypeError) as err:
        raise Fail(f"{path}: {err!r}", "see the film.json section of references/tool.md") from err
    return root, film


def whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_film(film: dict) -> None:
    if not isinstance(film, dict):
        raise ValueError("the file must hold one object")
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,39}", film["film"]):
        raise ValueError(f"film {film['film']!r} must be 3-40 of a-z, 0-9 and _, starting with a letter")
    for key in ("width", "height", "fps", "duration_ms"):
        if not whole(film[key]) or film[key] <= 0:
            raise ValueError(f"{key} must be a positive whole number")
    names = film["sources"]
    if not isinstance(names, list) or not names or any(not isinstance(n, str) or "/" in n for n in names):
        raise ValueError("sources must list one or more file names from the project folder")
    shots = film["shots"]
    for item in [*shots, *film.get("cues", [])]:
        if not isinstance(item, dict):
            raise ValueError(f"{item!r} must be an object with name and at_ms")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(item.get("name", ""))) or not whole(item.get("at_ms")):
            raise ValueError(f"{item!r} needs a name of letters, digits, _ or - and a whole at_ms")
    starts = [s["at_ms"] for s in shots]
    if not starts or starts[0] != 0:
        raise ValueError("the first shot must start at_ms 0")
    if any(b <= a for a, b in zip(starts, starts[1:])):
        raise ValueError("shots must be in order, each at_ms later than the last")
    if starts[-1] >= film["duration_ms"]:
        raise ValueError(f"shot {shots[-1]['name']!r} starts at or after duration_ms {film['duration_ms']}")
    for shot in shots:
        if shot["kind"] not in KINDS:
            raise ValueError(f"shot {shot['name']!r} kind must be one of {', '.join(KINDS)}")
    for cue in film.get("cues", []):
        if not 0 <= cue["at_ms"] < film["duration_ms"]:
            raise ValueError(f"cue {cue['name']!r} is outside the film")


def frame_at(ms: int, fps: int) -> int:
    """The first frame at or after a time: where a cut at that time shows."""
    return -(-ms * fps // 1000)


def ranges(film: dict) -> list[dict]:
    """Each shot's frames [start, end); by construction they cover the film with no gap or overlap."""
    fps = film["fps"]
    ends = [s["at_ms"] for s in film["shots"][1:]] + [film["duration_ms"]]
    out = []
    for shot, end in zip(film["shots"], ends):
        a, b = frame_at(shot["at_ms"], fps), frame_at(end, fps)
        if b <= a:
            raise Fail(f"shot {shot['name']!r} is shorter than one frame", "merge it with its neighbour in film.json")
        out.append({"name": shot["name"], "kind": shot["kind"], "start": a, "end": b})
    return out


def join_sources(root: Path, film: dict) -> str:
    parts = []
    for name in film["sources"]:
        path = root / name
        if not path.is_file():
            raise Fail(f"source {path} is missing", "fix the sources list in film.json")
        parts.append(path.read_text(encoding="utf-8").rstrip() + "\n")
    return "\n".join(parts).replace("@FILM@", film["film"])


def todo_lines(root: Path, film: dict) -> list[str]:
    left, text = [], ""
    for name in film["sources"]:
        source = (root / name).read_text(encoding="utf-8")
        text += source
        left += [f"{name}:{n}: {x.strip()}" for n, x in enumerate(source.splitlines(), 1) if any(p in x for p in PLACEHOLDERS)]
    dummy = (TEMPLATES / "card.png").read_bytes()
    assets = root / "assets"
    used = [p for p in sorted(assets.rglob("*.png")) if p.read_bytes() == dummy and p.name in text]
    return left + [f"assets/{p.relative_to(assets)}: still the placeholder picture" for p in used]


def hold(film: dict, home: Path) -> None:
    """One command at a time per film: a render reads the program, assets and sound that others would replace."""
    (home / "target").mkdir(exist_ok=True)
    handle = (home / "target" / f"{film['film']}.bsv-lock").open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as err:
        handle.close()
        raise Fail(f"another bsv command is using film {film['film']!r}", "wait for it to end, or stop it, then run this again") from err
    HELD.append(handle)


def sync(root: Path, film: dict, home: Path) -> Path:
    """Write the joined film and its assets into the checkout. Returns the film's program path."""
    name = film["film"]
    target = home / "src" / "examples" / "flagship" / f"{name}.blood"
    owner = f"{OWNER}{root}\n"
    if target.exists():
        last = target.read_text(encoding="utf-8").rsplit("\n", 2)[-2]
        whose = last.removeprefix(OWNER) if last.startswith(OWNER) else ""
        if not whose or (whose != str(root) and (Path(whose) / "film.json").is_file()):
            raise Fail(f"the film name {name!r} is taken by {whose or 'the engine'}", "set another \"film\" name in film.json")
    text = join_sources(root, film) + owner
    if not target.exists() or target.read_text(encoding="utf-8") != text:
        target.write_text(text, encoding="utf-8")
    store = home / "target" / f"{name}_assets"
    shutil.rmtree(store, ignore_errors=True)
    source = root / "assets"
    if source.is_dir():
        shutil.copytree(source, store)
    else:
        store.mkdir(parents=True)
    return home / "target" / name


def build(root: Path, film: dict, home: Path) -> Path:
    hold(film, home)
    program = sync(root, film, home)
    done = run(["./scripts/bloodshot", "build", film["film"]], cwd=home)
    if done.returncode or not program.is_file():
        raise Fail(
            f"the film does not compile:\n{done.stdout[-4000:]}",
            f"line numbers count from the top of {film['sources'][0]}, then on through the other sources in order",
        )
    return program


def film_env(film: dict, extra: dict[str, str] | None = None) -> dict[str, str]:
    return {**{k: str(v) for k, v in film.get("env", {}).items()}, **(extra or {})}


def cmd_new(args: argparse.Namespace) -> int:
    root = Path(args.folder).expanduser().resolve()
    liquid = args.template == "liquid"
    fmt = args.format
    film = {
        "film": args.name,
        "format": fmt,
        "width": 1920 if fmt == "landscape" else 1080,
        "height": 1080 if fmt == "landscape" else 1920,
        "fps": 60,
        "duration_ms": 8000,
        "sources": ["film.blood", "kit3d.blood"] + (["liquid.blood"] if liquid else []),
        "shots": [{"name": "card", "at_ms": 0, "kind": "3d"}]
        + ([] if liquid else [{"name": "flat", "at_ms": 2000, "kind": "flat"}])
        + [{"name": "hero", "at_ms": 3000, "kind": "3d"}],
        "cues": [{"name": "hit", "at_ms": 4500}],
        "engine_commit": COMMIT,
    }
    try:
        check_film(film)
    except ValueError as err:
        raise Fail(str(err), "pass another --name") from err
    text = (TEMPLATES / ("film_liquid.blood" if liquid else "film.blood")).read_text(encoding="utf-8")
    if fmt == "vertical":
        block = (TEMPLATES / "layout_vertical.blood").read_text(encoding="utf-8")
        text, swapped = re.subn(r"// layout:begin.*?// layout:end\n", lambda _: block, text, flags=re.S)
        if swapped != 1:
            raise Fail("the template has no single layout block", "reinstall this skill")
    taken = [n for n in ("film.json", *film["sources"], "assets/card.png") if (root / n).exists()]
    if taken:
        raise Fail(f"{root} already has {', '.join(taken)}", "choose another folder, or move those files away first")
    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "film.blood").write_text(text, encoding="utf-8")
    for name in film["sources"][1:]:
        shutil.copyfile(TEMPLATES / name, root / name)
    shutil.copyfile(TEMPLATES / "card.png", root / "assets" / "card.png")
    (root / "film.json").write_text(json.dumps(film, indent=2) + "\n", encoding="utf-8")
    say(f"created {root}: film.json, {', '.join(film['sources'])}, assets/card.png (placeholder)")
    return 0


# ── Verify and look ─────────────────────────────────────────────────────────


def lint(program: Path, film: dict, home: Path) -> dict:
    done = run([str(program), "--lint", "--json"], cwd=home, env=film_env(film))
    start = done.stdout.find('{"clean"')
    if start < 0:
        raise Fail(f"the film stopped before the check:\n{done.stdout[-2000:]}", "fix the error it names; pictures load from assets/")
    return json.JSONDecoder().raw_decode(done.stdout[start:])[0]


def chopped(audio: dict) -> list[str]:
    """Which ends of the sound are at full level."""
    return [text for end, text in (("sof", "start"), ("eof", "end")) if (audio.get(end) or {}).get("chop")] or ["edge"]


def verify(root: Path, film: dict, home: Path) -> Path:
    program = build(root, film, home)
    report = lint(program, film, home)
    want = frame_at(film["duration_ms"], film["fps"])
    if report["frames"] != want:
        raise Fail(
            f"the film has {report['frames']} frames but film.json says {film['duration_ms']} ms = {want}",
            "make duration_ms match the film's own length (T_STOP in the templates)",
        )
    if not report["clean"]:
        found = {k: v for k, v in report["findings"].items() if v and k != "total"}
        raise Fail(
            f"verifier: {report['findings']['total']} findings {json.dumps(found)}\nfirst: {json.dumps(report['first_defect'])}",
            "fix the first defect, then verify again; causes and fixes are in references/checks.md",
        )
    say(f"CLEAN: {report['frames']} frames, 0 findings")
    audio = report.get("audio_qa") or {}
    if audio:
        failed = [f"{k} ({' and '.join(chopped(audio))})" if k == "edge_chop" else k for k, ok in audio.get("checks", {}).items() if not ok]
        say(f"audio: {audio['integrated_lufs']} LUFS, {audio['true_peak_dbtp']} dBTP; checks failing: {', '.join(failed) or 'none'}")
    for line in todo_lines(root, film):
        warn(f"placeholder left: {line}")
    return program


def cmd_verify(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    verify(root, film, need_engine())
    return 0


def picks(film: dict) -> list[int]:
    """Both sides of every cut, steps of about a second inside long shots, and just before and after every cue."""
    out = set()
    last = frame_at(film["duration_ms"], film["fps"]) - 1
    for shot in ranges(film):
        length = shot["end"] - shot["start"]
        parts = min(max(2, round(length / film["fps"])), 8)
        out |= {shot["start"] + length * i // parts for i in range(parts)} | {shot["end"] - 1}
    for cue in film.get("cues", []):
        hit = frame_at(cue["at_ms"], film["fps"])
        out |= {hit - 1, hit + 2, hit + 30}
    return sorted(f for f in out if 0 <= f <= last)


def sheet(images: list[Path], out: Path, wide: bool) -> None:
    cell = "640x" if wide else "300x"
    labelled: list[str] = []
    for image in images:
        labelled += ["-label", image.stem, str(image)]
    font = ["-font", FONT] if Path(FONT).is_file() else []  # Homebrew's build may have no default font
    cmd = ["magick", "montage", *font, "-pointsize", "18", *labelled, "-geometry", f"{cell}+6+6", "-tile", "3x" if wide else "6x"]
    done = run([*cmd, "-background", "#333", "-fill", "white", "-quality", "92", str(out)])
    if done.returncode:
        raise Fail(f"contact sheet failed: {done.stdout[-500:]}", "check that magick works: magick -version")


def cmd_stills(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    home = need_engine()
    last = frame_at(film["duration_ms"], film["fps"]) - 1
    asked = [x.strip().removeprefix("f") for x in (args.at or "").split(",") if x.strip()]
    if any(not x.isdigit() or int(x) > last for x in asked):
        raise Fail(f"--at {args.at!r} is not a list of frames", f"give frame numbers from 0 to {last}, e.g. --at 0,120,270")
    frames = sorted({int(x) for x in asked}) or picks(film)
    program = build(root, film, home)
    out = root / "out" / ("stills-at" if asked else "stills")  # a close look keeps the review sheet
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    size = [] if args.full else ["--size", f"{film['width'] // 2}x{film['height'] // 2}", "--scale", "1"]
    at = ",".join(f"f{f}" for f in frames)
    done = run([str(program), "--stills", str(out), "--at", at, *size], cwd=home, env=film_env(film))
    images = [out / f"f{f}.png" for f in frames]
    if done.returncode or not all(p.is_file() for p in images):
        raise Fail(f"stills failed:\n{done.stdout[-1500:]}", "fix the error it names, then run stills again")
    sheet(images, out.with_suffix(".jpg"), film["width"] >= film["height"])
    say(f"{len(images)} stills in {out}\nsheet: {out.with_suffix('.jpg')}")
    return 0


# ── Render ──────────────────────────────────────────────────────────────────


def probe(path: Path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)]
    done = run(cmd)
    if done.returncode:
        raise Fail(f"ffprobe cannot read {path}: {done.stdout.strip()}", "delete it and render again")
    data = json.loads(done.stdout)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if not video:
        raise Fail(f"{path} has no video", "delete it and render again")
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    top, bottom = video["r_frame_rate"].split("/")
    return {
        "width": video["width"],
        "height": video["height"],
        "fps": int(top) / int(bottom),
        "codec": video["codec_name"],
        "frames": int(video["nb_read_frames"]),
        "audio": audio["codec_name"] if audio else None,
        "made_from": (data["format"].get("tags") or {}).get("comment", ""),
        "seconds": round(float(data["format"]["duration"]), 3),
        "mb": round(int(data["format"]["size"]) / 1e6, 1),
    }


def render_range(program: Path, film: dict, home: Path, a: int, b: int, kind: str, out: Path, draft: bool) -> float:
    cmd = [str(program), "--no-verify", "--no-audio", "--from", f"f{a}", "--to", f"f{b}"]
    env = None
    if draft:
        cmd += ["--size", f"{film['width'] // 2}x{film['height'] // 2}", "--scale", "1", "--shutter-samples", "1"]
        env = {"BLOODSHOT_SPP": "8"}
    else:
        cmd += ["--shutter-samples", KINDS[kind]]
    part = out.with_name(f"part-{out.name}")
    began = time.monotonic()
    done = run([*cmd, "-o", str(part)], cwd=home, env=film_env(film, env))
    if done.returncode or not part.is_file():
        raise Fail(f"rendering f{a}-f{b} failed:\n{done.stdout[-1500:]}", "fix the error it names, then render again; finished shots are kept")
    part.replace(out)
    return time.monotonic() - began


def cmd_estimate(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    home = need_engine()
    program = build(root, film, home)
    total = 0.0
    with tempfile.TemporaryDirectory(prefix="bsv-estimate.") as tmp:
        for shot in ranges(film):
            count = shot["end"] - shot["start"]
            low, high = min(2, count), min(14, count)
            a = shot["start"] + (count - high) // 2
            one = render_range(program, film, home, a, a + low, shot["kind"], Path(tmp) / "a.mp4", args.draft)
            two = render_range(program, film, home, a, a + high, shot["kind"], Path(tmp) / "b.mp4", args.draft)
            each = max(two - one, 0.0) / (high - low) if high > low else one / count
            cost = max(one - low * each, 0.0) + each * count
            total += cost
            say(f"{shot['name']:<16} {shot['kind']:<5} {count:>5} frames  {each:6.2f} s/frame  {cost / 60:6.1f} min")
    say(f"estimate: {total / 60:.1f} min on this Mac (sampled mid-shot; busy moments run slower)")
    return 0


def film_key(root: Path, film: dict, draft: bool, home: Path) -> str:
    """Changes when anything that affects a frame changes, so stale shots are never reused."""
    digest = hashlib.sha256(join_sources(root, film).encode())
    settings = {k: film.get(k) for k in ("width", "height", "fps", "env", "duration_ms", "shots")}
    digest.update(json.dumps([settings, draft, engine_commit(home)], sort_keys=True).encode())
    for path in sorted((root / "assets").rglob("*")):
        if path.is_file():
            digest.update(str(path.relative_to(root)).encode() + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()[:12]


def mp4_path(root: Path, film: dict, draft: bool) -> Path:
    return root / "out" / f"{film['film']}{'-draft' if draft else ''}.mp4"


def cmd_render(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    home = need_engine()
    left = todo_lines(root, film)
    if left and not args.draft:
        raise Fail("placeholders are left:\n  " + "\n  ".join(left), "write the real copy and replace the picture, or render with --draft")
    key = film_key(root, film, args.draft, home)
    program = verify(root, film, home)
    if key != film_key(root, film, args.draft, home):
        raise Fail("the sources changed while the film was building", "stop editing, then render again")
    out = mp4_path(root, film, args.draft)
    quality = "draft" if args.draft else "final"
    parts = root / "out" / "shots" / f"{quality}-{key}"
    parts.mkdir(parents=True, exist_ok=True)
    plan = ranges(film)
    listing = []
    for n, shot in enumerate(plan, 1):
        clip = parts / f"{shot['start']:06d}-{shot['end']:06d}-{shot['kind']}.mp4"
        listing.append(f"file '{clip.name}'\n")
        if clip.is_file():
            say(f"[{n}/{len(plan)}] {shot['name']}: kept from an earlier run")
            continue
        took = render_range(program, film, home, shot["start"], shot["end"], shot["kind"], clip, args.draft)
        say(f"[{n}/{len(plan)}] {shot['name']}: f{shot['start']}-f{shot['end']} in {took:.0f} s")
    (parts / "list.txt").write_text("".join(listing), encoding="utf-8")
    sound = home / "target" / f"{film['film']}.wav"
    if not sound.is_file():
        raise Fail(f"the film wrote no sound at {sound}", "write it with bloodshot.write_wav_i16 to target/@FILM@.wav, as the templates do")
    joined = parts / "joined.mp4"
    join = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(parts / "list.txt"), "-i", str(sound)]
    join += ["-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-metadata", f"comment=bsv:{key}"]
    join += ["-movflags", "+faststart", str(joined)]
    done = run(join)
    if done.returncode:
        raise Fail(f"joining the shots failed: {done.stdout[-800:]}", f"delete {parts}, then render again")
    facts = probe(joined)
    want = frame_at(film["duration_ms"], film["fps"])
    if facts["frames"] != want:
        raise Fail(f"the joined film has {facts['frames']} frames, expected {want}", f"delete {parts}, then render again")
    joined.replace(out)
    for old in parts.parent.glob(f"{quality}-*"):
        shutil.rmtree(old)
    if not any(parts.parent.iterdir()):
        parts.parent.rmdir()
    say(f"rendered: {out} ({facts['width']}x{facts['height']}, {facts['seconds']} s, {facts['mb']} MB)")
    return 0


# ── Check the finished file ─────────────────────────────────────────────────


def judge(film: dict, facts: dict, qa: dict, draft: bool, key: str) -> list[dict]:
    """Rows of {check, ok, detail}. ok None means a person has to judge."""
    half = 2 if draft else 1
    size = (film["width"] // half, film["height"] // half)
    want = frame_at(film["duration_ms"], film["fps"])
    same = facts["made_from"] == f"bsv:{key}"
    rows = [
        {"check": "up to date", "ok": same, "detail": "made from the current sources" if same else "sources, assets or settings changed since: render again"},
        {"check": "size", "ok": (facts["width"], facts["height"]) == size, "detail": f"{facts['width']}x{facts['height']}"},
        {"check": "frame rate", "ok": math.isclose(facts["fps"], film["fps"]), "detail": f"{facts['fps']:g} fps"},
        {"check": "frames", "ok": facts["frames"] == want, "detail": f"{facts['frames']} of {want}"},
        {"check": "codecs", "ok": facts["codec"] == "h264" and facts["audio"] == "aac", "detail": f"{facts['codec']} + {facts['audio']}"},
    ]
    picture = qa.get("picture") or {}
    peaks = f"peak {picture.get('peak_general_flashes_per_s')} general, {picture.get('peak_red_flashes_per_s')} red flashes/s"
    rows.append({"check": "flash safety", "ok": picture.get("flash_violations") == 0, "detail": peaks})
    for name in ("black_head_frames", "black_tail_frames", "low_luma_spans", "frozen_spans"):
        if picture.get(name):
            rows.append({"check": f"picture {name}", "ok": None, "detail": f"{json.dumps(picture[name])}: {PICTURE_HINT}"})
    audio = qa.get("audio") or {}
    if not audio:
        rows.append({"check": "sound", "ok": False, "detail": "the engine measured no sound"})
    else:
        loud = audio.get("integrated_lufs")
        rows.append({"check": "loudness", "ok": loud is not None and -20 <= loud <= -13, "detail": f"{loud} LUFS"})
        for name, ok in (audio.get("checks") or {}).items():
            if name == "edge_chop" and not ok:
                ends = chopped(audio)
                hint = "the sound is cut off: fade it out" if "end" in ends else "right when music starts on frame 0"
                rows.append({"check": f"audio {name}", "ok": None, "detail": f"full level at the {' and '.join(ends)}: {hint}"})
            elif not ok:
                rows.append({"check": f"audio {name}", "ok": False if name in ("clicks", "dc") else None, "detail": f"failed: {AUDIO_HINTS.get(name, 'see qa.audio in check.json')}"})
    measured = {c["name"]: c for c in qa.get("cues") or []}
    for wanted in film.get("cues", []):
        cue = measured.get(wanted["name"], {"name": wanted["name"]})
        gap, change = cue.get("delta_ms"), cue.get("video_luma_delta") or 0
        if gap is None:
            ok, detail = None, "no clear sound or change found there"
        elif abs(gap) > 100:
            ok, detail = False, f"sound to picture {gap} ms"
        elif change < 0.01:
            ok, detail = None, f"sound on time, but the picture hardly changes ({change}): look at the frames around it"
        else:
            ok, detail = True, f"sound to picture {gap} ms"
        rows.append({"check": f"cue {cue['name']}", "ok": ok, "detail": detail})
    rows.append({"check": "listening", "ok": None, "detail": "nobody has heard this file; a person must listen to it"})
    return rows


def cmd_check(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    home = need_engine()
    path = mp4_path(root, film, args.draft)
    report = root / "out" / f"check{'-draft' if args.draft else ''}.json"
    if not path.is_file():
        raise Fail(f"{path} does not exist", "render it first")
    facts = probe(path)
    with tempfile.TemporaryDirectory(prefix="bsv-check.") as tmp:
        frames = Path(tmp) / "f"
        frames.mkdir()
        wave = Path(tmp) / "a.wav"
        wide = film["width"] >= film["height"]
        scale = "scale=960:-2" if wide else "scale=-2:960"
        steps = [["-i", str(path), "-vf", scale, "-start_number", "0", str(frames / "%06d.png")]]
        steps.append(["-i", str(path), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(wave)])
        for step in steps:
            done = run(["ffmpeg", "-v", "error", "-y", *step])
            if done.returncode:
                raise Fail(f"decoding failed: {done.stdout[-600:]}", "delete the file and render again")
        cmd = ["./scripts/bloodshot", "qa", "--frames", str(frames), "--fps", str(film["fps"]), "--audio", str(wave), "--json"]
        cues = [f"{c['name']}:{c['at_ms'] / 1000:g}" for c in film.get("cues", [])]
        done = run(cmd + (["--cues", ",".join(cues)] if cues else []), cwd=home)
        start = done.stdout.find('{"passed"')
        if start < 0:
            raise Fail(f"the engine's qa gave no report:\n{done.stdout[-1500:]}", "run it by hand: bsv.py engine qa --help")
        qa = json.JSONDecoder().raw_decode(done.stdout[start:])[0]
        shots = []
        for f in picks(film):
            decoded = frames / f"{f:06d}.png"
            if decoded.is_file():
                shots.append(decoded.replace(Path(tmp) / f"f{f}.png"))
        sheet(shots, report.with_suffix(".jpg"), wide)
    rows = judge(film, facts, qa, args.draft, film_key(root, film, args.draft, home))
    body = {"file": str(path), "engine_commit": engine_commit(home), "facts": facts, "checks": rows, "qa": qa}
    report.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        say(f"{ {True: 'pass', False: 'FAIL', None: 'judge'}[row['ok']]:<6} {row['check']}: {row['detail']}")
    say(f"sheet of the decoded file: {report.with_suffix('.jpg')}")
    return 1 if any(row["ok"] is False for row in rows) else 0


def cmd_clean(args: argparse.Namespace) -> int:
    """Remove what this film left in the engine. The project folder is not touched."""
    root, film = load(args.folder)
    home = need_engine()
    name = film["film"]
    source = home / "src" / "examples" / "flagship" / f"{name}.blood"
    if not source.is_file() or not source.read_text(encoding="utf-8").endswith(f"{OWNER}{root}\n"):
        raise Fail(f"the engine holds no film {name!r} made from {root}", "nothing to clean")
    hold(film, home)
    source.unlink()
    shutil.rmtree(home / "target" / f"{name}_assets", ignore_errors=True)
    for left in (name, f"{name}.wav", f"{name}.bsv-lock"):
        (home / "target" / left).unlink(missing_ok=True)
    say(f"removed {name} from {home}")
    return 0


# ── Pass-through ────────────────────────────────────────────────────────────


def passthrough(cmd: list[str], home: Path, env: dict[str, str] | None = None) -> int:
    done = run(cmd, cwd=home, env=env)
    say(done.stdout)
    return done.returncode


def cmd_engine(args: argparse.Namespace) -> int:
    home = need_engine()
    if args.args and args.args[0] == "measure":
        return passthrough(["./scripts/measure", *args.args[1:]], home)
    return passthrough(["./scripts/bloodshot", *args.args], home)


def cmd_film(args: argparse.Namespace) -> int:
    root, film = load(args.folder)
    home = need_engine()
    return passthrough([str(build(root, film, home)), *args.args], home, film_env(film))


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="bsv.py", description="Make 3D films with a pinned Bloodshot checkout.")
    sub = top.add_subparsers(dest="command", required=True)

    def add(name: str, func, text: str, folder: bool = True) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(func=func)
        if folder:
            p.add_argument("folder", help="project folder")
        return p

    add("preflight", cmd_preflight, "Report whether this Mac can render (JSON).", folder=False)
    p = add("setup", cmd_setup, "Clone and install the pinned engine into the cache folder.", folder=False)
    p.add_argument("--yes", action="store_true", help="the user agreed to the download and the prebuilt compiler")
    p = add("new", cmd_new, "Create a project from a template.")
    p.add_argument("--name", required=True, help="film name: a-z, 0-9, _")
    p.add_argument("--format", choices=["landscape", "vertical"], default="landscape")
    p.add_argument("--template", choices=["card", "liquid"], default="card")
    add("verify", cmd_verify, "Build, run the engine's verifier and compare the length with film.json.")
    p = add("stills", cmd_stills, "Render stills and a labelled contact sheet.")
    p.add_argument("--at", help="frames, e.g. 0,120,270 (default: cuts, middles and cues)")
    p.add_argument("--full", action="store_true", help="delivery size instead of half")
    p = add("estimate", cmd_estimate, "Time a few frames of each shot and extrapolate.")
    p.add_argument("--draft", action="store_true")
    p = add("render", cmd_render, "Verify, render shot by shot, join, add sound. Resumes after a stop.")
    p.add_argument("--draft", action="store_true", help="half size, low samples, placeholders allowed")
    p = add("check", cmd_check, "Check the finished file and make a sheet of its decoded frames.")
    p.add_argument("--draft", action="store_true", help="check the draft render")
    add("clean", cmd_clean, "Remove this film's copies from the engine folder; the project stays.")
    p = add("engine", cmd_engine, "Run ./scripts/bloodshot in the checkout: engine catalog \"Stage.image\" --limit 5 --json", folder=False)
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = add("film", cmd_film, "Run the built film with its own flags: film <folder> --dump-layout f90 --json")
    p.add_argument("args", nargs=argparse.REMAINDER)
    return top


def stop(*_: object) -> None:
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    signal.signal(signal.SIGTERM, stop)  # so that a stopped render also stops the engine
    try:
        return args.func(args)
    except Fail as err:
        print(f"error: {err}", file=sys.stderr)
        if err.fix:
            print(f"fix: {err.fix}", file=sys.stderr)
        return err.code
    except KeyboardInterrupt:
        print("stopped; finished shots are kept, run render again to go on", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
