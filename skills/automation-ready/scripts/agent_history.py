#!/usr/bin/env python3
"""Summarise how Claude Code sessions in one repository spent their tool time.

Read-only and offline. Prints counts, durations and `<transcript>:<line>` references,
never a command line, a file's content or an error message: transcripts can hold secrets.

The transcript format is internal to Claude Code and changes between versions, so every
record is parsed fail-soft and the lines that could not be read are counted.

Exit codes: 0 report printed, 2 bad arguments, 3 no tool call found for this repository.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sys

# The user answers these, so their time is not a tool's.
USER_TOOLS = {"AskUserQuestion", "ExitPlanMode", "EnterPlanMode"}
# These wait for other agents, whose own calls are counted from their own transcripts.
DELEGATING_TOOLS = {"Agent", "Task", "Workflow", "SendMessage", "TaskOutput"}
# Skipped when naming a compound command: `cd x && npm test` is `npm test`.
SETUP_PROGRAMS = {"cd", "echo", "export", "set", "source", ".", "true", "mkdir", "pushd", "popd", "printf"}
KEYWORDS = {"if", "then", "else", "elif", "while", "until", "do", "!", "{", "("}
BLOCK_WORDS = {"for", "case", "fi", "done", "esac", "}", ")", "function"}
WRAPPERS = {"sudo", "time", "nice", "env", "command", "nohup", "exec"}
SUBCOMMAND_PROGRAMS = {
    "git", "gh", "npm", "pnpm", "yarn", "bun", "npx", "uv", "uvx", "pip", "pip3", "cargo", "go", "docker",
    "make", "just", "task", "pre-commit", "poetry", "dotnet", "gradle", "gradlew", "mvn", "swift", "bundle",
    "terraform", "kubectl", "brew", "asm",
}
SAFE_WORD = re.compile(r"^[A-Za-z][A-Za-z0-9_:.-]{0,30}$")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# A shell call stops after 10 minutes at most, so a longer gap is an unanswered prompt,
# a suspended machine or an interrupted session, not work.
LONGEST_CALL_S = 660
SEGMENT = re.compile(r"&&|\|\||[;\n|]")

# First match wins. Only results the transcript marks as errors are classified.
ERROR_CLASSES = [
    ("declined", re.compile(r"user (?:doesn't|does not) want|permission .{0,60}denied|requested permissions|"
                            r"tool call skipped|request interrupted", re.I)),
    ("out-of-memory", re.compile(r"out of memory|heap limit|ENOMEM|cannot allocate memory|exit code 137|^Killed", re.I | re.M)),
    ("disk-full", re.compile(r"no space left on device|ENOSPC", re.I)),
    ("cpu-or-process-limit", re.compile(r"resource temporarily unavailable|EAGAIN|too many open files|EMFILE", re.I)),
    ("timeout", re.compile(r"timed? ?out|exit code 124", re.I)),
    ("edit-mismatch", re.compile(r"string to replace not found|has not been read|modified since read|matches of the string", re.I)),
    ("bad-tool-input", re.compile(r"InputValidationError|invalid (?:input|parameters?|arguments?)", re.I)),
    ("not-found", re.compile(r"command not found|no such file|ModuleNotFoundError|cannot find module|does not exist", re.I)),
    ("exit-nonzero", re.compile(r"exit code \d+", re.I)),
]
COMPUTE_CLASSES = {"out-of-memory", "disk-full", "cpu-or-process-limit", "timeout"}


def command_key(command: str) -> str:
    """Name a shell command by program and subcommand only: arguments may hold secrets."""
    fallback = "shell"
    for segment in SEGMENT.split(command):
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            words = segment.split()
        while words and (ASSIGNMENT.match(words[0]) or words[0] in WRAPPERS | KEYWORDS):
            words = words[1:]
        if not words:
            continue
        if words[0] in BLOCK_WORDS:
            continue
        program = os.path.basename(words[0])
        if not SAFE_WORD.match(program) and program != ".":
            continue
        if program in SETUP_PROGRAMS:
            fallback = program if fallback == "shell" else fallback
            continue
        if re.match(r"^python[0-9.]*$", program):
            if "-m" in words[1:3]:
                module = words[words.index("-m") + 1:][:1]
                return f"python -m {module[0]}" if module and SAFE_WORD.match(module[0]) else "python -m"
            script = os.path.basename(words[1]) if len(words) > 1 else ""
            return f"python {script}" if script.endswith(".py") and SAFE_WORD.match(script) else "python"
        if program in {"bash", "sh", "zsh"}:
            script = os.path.basename(words[1]) if len(words) > 1 else ""
            return f"{program} {script}" if script.endswith(".sh") and SAFE_WORD.match(script) else program
        if program in SUBCOMMAND_PROGRAMS:
            rest = [w for w in words[1:] if not w.startswith("-")]
            take = 2 if program in {"npm", "pnpm", "yarn", "bun", "gh", "uv"} and rest[:1] != ["test"] else 1
            safe = []
            for word in rest[:take]:
                if not SAFE_WORD.match(word):
                    break
                safe.append(word)
            return " ".join([program, *safe])
        return program
    return fallback


def parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def result_text(block: dict) -> str:
    content = block.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
    return ""


def classify(text: str) -> str:
    # The failure is at one end of a long log: skip the middle, where tests print anything.
    window = text if len(text) <= 6000 else text[:3000] + "\n" + text[-3000:]
    for name, pattern in ERROR_CLASSES:
        if pattern.search(window):
            return name
    return "other"


def git_common_dir(repo: Path) -> Path | None:
    """The shared .git directory, also from inside a linked worktree or a subfolder."""
    for folder in [repo, *repo.parents]:
        dot_git = folder / ".git"
        if dot_git.is_dir():
            return dot_git
        if dot_git.is_file():
            text = dot_git.read_text(encoding="utf-8", errors="replace").strip()
            if not text.startswith("gitdir: "):
                return None
            git_dir = (folder / text[8:]).resolve()
            common = git_dir / "commondir"
            return (git_dir / common.read_text(encoding="utf-8").strip()).resolve() if common.is_file() else git_dir
    return None


def repo_roots(repo: Path) -> list[str]:
    """The repository's path plus every linked worktree, where agents often run."""
    roots = [str(repo)]
    try:
        common = git_common_dir(repo)
        if common is not None:
            if common.name == ".git":
                roots.append(str(common.parent))
            for pointer in sorted(common.glob("worktrees/*/gitdir")):
                roots.append(str(Path(pointer.read_text(encoding="utf-8", errors="replace").strip()).parent))
    except OSError:
        pass
    return list(dict.fromkeys(roots))


def inside(cwd: object, roots: list[str]) -> bool:
    return isinstance(cwd, str) and any(cwd == r or cwd.startswith(r.rstrip("/") + "/") for r in roots)


def transcripts(config_dirs: list[Path], roots: list[str], cutoff: datetime) -> list[Path]:
    prefixes = [re.sub(r"[^A-Za-z0-9]", "-", root)[:200] for root in roots]
    found: dict[str, Path] = {}
    for config in config_dirs:
        projects = config / "projects"
        if not projects.is_dir():
            continue
        for folder in projects.iterdir():
            if not folder.is_dir() or not any(folder.name.startswith(p) for p in prefixes):
                continue
            for path in folder.rglob("*.jsonl"):
                try:
                    if path.stat().st_mtime >= cutoff.timestamp():
                        found[os.path.realpath(path)] = path
                except OSError:
                    continue
    return sorted(found.values())


def read_calls(paths: list[Path], roots: list[str], cutoff: datetime) -> tuple[list[dict], int]:
    """Pair each tool call with its result. A resumed session copies records: ids are kept once."""
    calls: dict[str, dict] = {}
    unread = 0
    for path in paths:
        session = path.parent.parent.name if path.parent.name == "subagents" else path.stem
        try:
            handle = path.open(encoding="utf-8", errors="replace")
        except OSError:
            unread += 1
            continue
        with handle:
            for number, line in enumerate(handle, 1):
                if '"tool_use' not in line and '"tool_result' not in line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    unread += 1
                    continue
                if not isinstance(record, dict) or record.get("type") not in {"assistant", "user"}:
                    continue
                message = record.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                when = parse_time(record.get("timestamp"))
                if not isinstance(content, list) or when is None:
                    continue
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "tool_use" and block.get("id") not in calls:
                        if when < cutoff or not inside(record.get("cwd"), roots):
                            continue
                        data = block.get("input") if isinstance(block.get("input"), dict) else {}
                        name = str(block.get("name"))
                        command = data.get("command") if name == "Bash" else None
                        calls[block.get("id")] = {
                            "tool": name,
                            "key": f"Bash: {command_key(command)}" if isinstance(command, str) else name,
                            "digest": hashlib.sha256(command.encode()).hexdigest() if isinstance(command, str) else None,
                            "background": bool(data.get("run_in_background")),
                            "start": when, "end": None, "error": None,
                            "session": session, "ref": f"{path}:{number}",
                        }
                    elif block.get("type") == "tool_result":
                        call = calls.get(block.get("tool_use_id"))
                        if call is None or call["end"] is not None:
                            continue
                        call["end"] = when
                        if block.get("is_error"):
                            call["error"] = classify(result_text(block))
                            call["ref"] = f"{path}:{number}"
    return list(calls.values()), unread


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def seconds(call: dict) -> float:
    return max(0.0, (call["end"] - call["start"]).total_seconds())


def peak_overlap(calls: list[dict], minimum: float) -> int:
    """Most calls of at least `minimum` seconds that ran at the same moment."""
    events = []
    for call in calls:
        if seconds(call) >= minimum:
            events += [(call["start"], 1), (call["end"], -1)]
    running = peak = 0
    for _, step in sorted(events, key=lambda e: (e[0], e[1])):
        running += step
        peak = max(peak, running)
    return peak


def summarise(calls: list[dict], top: int) -> dict:
    finished = [c for c in calls if c["end"] is not None and c["tool"] not in USER_TOOLS | DELEGATING_TOOLS
                and not c["background"] and c["error"] != "declined"]
    timed = [c for c in finished if seconds(c) <= LONGEST_CALL_S]
    groups: dict[str, list[dict]] = defaultdict(list)
    for call in timed:
        groups[call["key"]].append(call)
    slow = []
    for key, items in groups.items():
        secs = [seconds(c) for c in items]
        slowest = items[secs.index(max(secs))]
        slow.append({"key": key, "calls": len(items), "total_s": round(sum(secs), 1),
                     "median_s": round(percentile(secs, 0.5), 1), "p90_s": round(percentile(secs, 0.9), 1),
                     "max_s": round(max(secs), 1), "errors": sum(c["error"] is not None for c in items),
                     "slowest": slowest["ref"]})
    slow.sort(key=lambda row: -row["total_s"])

    failed: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for call in calls:
        if call["error"] and call["error"] != "declined":
            failed[(call["key"], call["error"])].append(call)
    failures = [{"key": key, "class": kind, "count": len(items), "sessions": len({c["session"] for c in items}),
                 "examples": [c["ref"] for c in items[-3:]]} for (key, kind), items in failed.items()]
    failures.sort(key=lambda row: (-row["sessions"], -row["count"]))

    repeated: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for call in timed:
        if call["digest"]:
            repeated[(call["session"], call["digest"])].append(call)
    repeats: dict[str, dict] = {}
    for items in repeated.values():
        if len(items) < 3:
            continue
        row = repeats.setdefault(items[0]["key"], {"key": items[0]["key"], "extra_runs": 0, "extra_s": 0.0})
        secs = sorted(seconds(c) for c in items)
        row["extra_runs"] += len(items) - 1
        row["extra_s"] = round(row["extra_s"] + sum(secs[:-1]), 1)

    bash = [c for c in timed if c["tool"] == "Bash"]
    starts = [c["start"] for c in calls]
    return {
        "sessions": len({c["session"] for c in calls}), "calls": len(calls),
        "from": min(starts).date().isoformat(), "to": max(starts).date().isoformat(),
        "tool_time_s": round(sum(row["total_s"] for row in slow), 1),
        "slow": slow[:top],
        "compute": {"peak_parallel_bash_30s": peak_overlap(bash, 30),
                    "limits_hit": [f for f in failures if f["class"] in COMPUTE_CLASSES][:top]},
        "failures": failures[:top],
        "repeats": sorted(repeats.values(), key=lambda row: -row["extra_s"])[:top],
        "waits_left_out": len(finished) - len(timed),
        "declined": sum(c["error"] == "declined" for c in calls),
    }


def render(report: dict) -> str:
    out = [f"sessions={report['sessions']} calls={report['calls']} from={report['from']} to={report['to']} "
           f"tool_time={report['tool_time_s'] / 60:.0f}min transcripts={report['transcripts']} "
           f"unread_lines={report['unread_lines']}", "", "SLOW TOOL CALLS (by total time)",
           f"{'total':>8} {'calls':>6} {'median':>8} {'p90':>8} {'max':>8} {'err':>4}  tool"]
    for row in report["slow"]:
        out.append(f"{row['total_s']:>7.0f}s {row['calls']:>6} {row['median_s']:>7.1f}s {row['p90_s']:>7.1f}s "
                   f"{row['max_s']:>7.0f}s {row['errors']:>4}  {row['key']}  slowest={row['slowest']}")
    out += ["", f"COMPUTE (peak parallel shell calls of 30 s or more: {report['compute']['peak_parallel_bash_30s']})"]
    out += [f"  {r['class']}: {r['count']}x in {r['sessions']} session(s)  {r['key']}  e.g. {r['examples'][-1]}"
            for r in report["compute"]["limits_hit"]] or ["  no limit hit"]
    out += ["", "RECURRING FAILURES (by sessions)"]
    out += [f"  {r['count']}x in {r['sessions']} session(s)  {r['class']}  {r['key']}  e.g. {', '.join(r['examples'])}"
            for r in report["failures"]] or ["  none"]
    out += ["", "IDENTICAL COMMAND RUN 3+ TIMES IN ONE SESSION"]
    out += [f"  {r['extra_runs']} extra runs, {r['extra_s']:.0f}s  {r['key']}" for r in report["repeats"]] or ["  none"]
    out += ["", f"Left out: {report['waits_left_out']} call(s) over {LONGEST_CALL_S}s (a wait, not work), "
                f"{report['declined']} declined or skipped.",
            "Times run from the call to its result, so they include a short wait for a permission answer or for "
            "calls sent in the same batch."]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarise Claude Code tool time for one repository (read-only).")
    parser.add_argument("--repo", default=".", help="repository path (default: current directory)")
    parser.add_argument("--days", type=int, default=30, help="how far back to read (default: 30)")
    parser.add_argument("--config-dir", action="append", default=[],
                        help="Claude Code config directory; repeat for several (default: $CLAUDE_CONFIG_DIR and ~/.claude)")
    parser.add_argument("--top", type=int, default=15, help="rows per table (default: 15)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    if args.days < 1 or args.top < 1:
        parser.error("--days and --top must be 1 or more")
    repo = Path(args.repo).expanduser().resolve()
    if not repo.is_dir():
        parser.error(f"--repo is not a directory: {repo}")
    dirs = args.config_dir or [d for d in (os.environ.get("CLAUDE_CONFIG_DIR"), "~/.claude") if d]
    configs = [Path(d).expanduser() for d in dirs]
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    roots = repo_roots(repo)
    paths = transcripts(configs, roots, cutoff)
    calls, unread = read_calls(paths, roots, cutoff)
    if not calls:
        print(f"Error: no tool call from the last {args.days} days for {repo} in {', '.join(map(str, configs))}. "
              "Pass --config-dir for another profile, or raise --days.", file=sys.stderr)
        return 3
    report = {"repo": str(repo), "days": args.days, "transcripts": len(paths), "unread_lines": unread,
              **summarise(calls, args.top)}
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
