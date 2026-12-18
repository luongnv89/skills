#!/usr/bin/env python3
"""Mechanical steps of the agent-text-audit skill (SKILL.md phases 1, 3 and 4; references/ablation.md).

Usage: agent_text_audit.py <subcommand> [options]

  inventory   list agent-facing text files: class, load mode, bytes, lines (read-only)
  conditions  validate and freeze prereg.json, then export one single-commit repo per run and
              probe one untouched copy per task and condition (baseline.json)
              (--check validates only; --reset ID rebuilds one run)
  opens       read the run transcripts: which text each run opened, which runs leaked
  probe       snapshot each run's patch, then run the registered probe commands
  blind       write the judge packet: blinded patches, artifacts, task and rubric
  score       apply the registered prune rule and write the scorecard

Stdlib only. It never edits, commits to, or deletes from the audited repository;
everything it writes goes under --work.
"""

import argparse
import fnmatch
import glob
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT_NAMES = {
    "agents.md",
    "agents.override.md",
    "claude.md",
    "claude.local.md",
    "gemini.md",
    "agent.md",
    ".cursorrules",
    ".windsurfrules",
    ".clinerules",
    "copilot-instructions.md",
}
RULE_DIRS = (
    ".cursor/rules/",
    ".claude/rules/",
    ".windsurf/rules/",
    ".github/instructions/",
    ".clinerules/",
    ".roo/rules/",
    ".continue/rules/",
    ".kiro/steering/",
)
COMMAND_DIRS = (
    ".claude/commands/",
    ".claude/agents/",
    ".codex/prompts/",
    ".cursor/commands/",
    ".github/prompts/",
    ".opencode/command/",
)
HOME_AGENT_DIRS = (".claude", ".agents", ".codex", ".cursor", ".gemini")
HOME_TEXT_PARTS = ("/skills/", "/commands/", "/rules/", "/agents/", "/plugins/")
DOC_DIRS = {
    "docs",
    "doc",
    "architecture",
    "adr",
    "adrs",
    "spec",
    "specs",
    "design",
    "rfcs",
}
DOC_NAME = re.compile(
    r"^(architecture|design|spec|specification|conventions|style[-_]?guide|contributing|development|testing|adr[-_]?\d*)\b",
    re.I,
)
TEXT_EXT = (".md", ".mdc", ".mdx", ".rst", ".txt")
CLASS_ORDER = ("root", "rule", "skill", "doc")
IMPORT = re.compile(r"(?:^|\s)@([\w./-]+\.(?:md|mdc|mdx|txt))\b")
ABS_PATH = re.compile(r"(?<![\w.-])(?:~/|/)[^\s\"'\x60;|&<>()]*")
BROAD_READ = re.compile(
    r"(?<![\w-])(rg|find|cat\s+\S*\*|grep(?:\s+-\S+)*?\s+"
    r"(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive|--dereference-recursive|--directories=recurse))(?![\w-])"
)
CONDITIONS = ("A", "B", "C")
MIN_VALID_RUNS = 3
PROBE_TIMEOUT = 600
GIT_ID = [
    "-c",
    "user.name=agent-text-audit",
    "-c",
    "user.email=audit@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "core.hooksPath=" + os.devnull,
]
HINTS = {
    "prereg.json": "Write it from the template in references/ablation.md before running conditions.",
    "manifest.json": "Run the conditions subcommand first.",
    "key.json": "Run the conditions subcommand first.",
    "opens.json": "Run the opens subcommand first: no run is graded before its leak audit.",
    "probe.json": "Run the probe subcommand first.",
    "score.json": "The judge has not scored this attempt yet.",
}


def die(message, code=2):
    print("Error: " + message, file=sys.stderr)
    sys.exit(code)


def git_try(repo, *args):
    """Run git and return (exit code, stdout, stderr); undecodable bytes are replaced, never fatal."""
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout, proc.stderr


def git(repo, *args, check=True):
    code, out, err = git_try(repo, *args)
    if check and code != 0:
        die(
            "git %s failed in %s: %s"
            % (" ".join(args), repo, err.strip() or out.strip())
        )
    return out


def repo_root(path):
    proc = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        die(
            "%s is not inside a git repository. Pass the repository path as REPO."
            % path
        )
    return Path(proc.stdout.strip()).resolve()


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        die("%s not found at %s. %s" % (what, path, HINTS.get(what, "")))
    except (OSError, ValueError) as exc:
        die("%s at %s is not readable JSON: %s" % (what, path, exc))


def write_json(path, data):
    Path(path).write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def remote_slug(repo):
    """owner/name of origin, or of the first remote when there is no origin; '' without a remote."""
    names = git(repo, "remote", check=False).split()
    if not names:
        return ""
    url = git(
        repo,
        "remote",
        "get-url",
        "origin" if "origin" in names else names[0],
        check=False,
    )
    match = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return match.group(1) if match else ""


def text_stat(path):
    """(bytes, lines) of a text file; a symlink counts as its link, not as a second copy of its target."""
    if os.path.islink(path):
        return os.lstat(path).st_size, 0
    data = Path(path).read_bytes()
    return len(data), data.count(b"\n") + (
        1 if data and not data.endswith(b"\n") else 0
    )


def frozen_digest(work, prereg):
    """One hash over prereg.json and every file the registration points to under --work."""
    names = {"prereg.json"}
    for task in prereg.get("tasks", []):
        names.add(str(task.get("prompt_file")))
    for spec in prereg.get("conditions", {}).values():
        names.update(str(v) for v in spec.get("replace", {}).values())
    for folder in ("tasks", "minimal", "probes"):
        names.update(
            str(p.relative_to(work)) for p in (work / folder).rglob("*") if p.is_file()
        )
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(
            name.encode() + b"\0" + hashlib.sha256((work / name).read_bytes()).digest()
        )
    return digest.hexdigest()


def verify_frozen(work, prereg, manifest):
    try:
        same = frozen_digest(work, prereg) == manifest["frozen_sha256"]
    except (OSError, AttributeError, KeyError, TypeError):
        same = False
    if not same:
        die(
            "the registration (prereg.json, tasks/, minimal/, probes/) changed after the runs were built, so "
            "the registered prune rule is void. Restore the frozen files, or register again in a new --work "
            "and rerun."
        )


# ---------------------------------------------------------------- inventory


def list_files(repo, tracked_only=False):
    args = (
        ["ls-files", "-z"]
        if tracked_only
        else ["ls-files", "-z", "-c", "-o", "--exclude-standard"]
    )
    names = [n for n in git(repo, *args).split("\0") if n]
    return sorted(
        set(
            n
            for n in names
            if (Path(repo) / n).is_file() or (Path(repo) / n).is_symlink()
        )
    )


def classify(files, repo, include=(), exclude=()):
    """Return {path: {"class", "load", "bytes", "lines"}} for the agent-facing text files."""
    known = set(files)
    skill_dirs = sorted(
        {
            str(Path(n).parent).replace(os.sep, "/") + "/"
            for n in files
            if Path(n).name == "SKILL.md"
        }
    )
    found = {}
    for name in files:
        low = name.lower()
        base = low.rsplit("/", 1)[-1]
        if (
            any(fnmatch.fnmatch(name, pat) for pat in exclude)
            or not (Path(repo) / name).is_file()
        ):
            continue
        cls = None
        if base in ROOT_NAMES:
            cls = "root"
        elif any("/" + d in "/" + low for d in RULE_DIRS):
            cls = "rule"
        elif low.endswith(TEXT_EXT) and (
            any(name.startswith(d) for d in skill_dirs)
            or any("/" + d in "/" + low for d in COMMAND_DIRS)
        ):
            cls = "skill"
        elif low.endswith(TEXT_EXT) and (
            DOC_DIRS & set(low.split("/")[:-1]) or DOC_NAME.match(base)
        ):
            cls = "doc"
        elif any(fnmatch.fnmatch(name, pat) for pat in include):
            cls = "doc"
        if cls:
            found[name] = {
                "class": cls,
                "load": "auto" if cls in ("root", "rule") else "on-demand",
            }
    # A file that a root file imports with @path is loaded together with it.
    queue = [n for n, row in found.items() if row["class"] == "root"]
    seen = set(queue)
    while queue:
        name = queue.pop()
        try:
            text = (Path(repo) / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for target in IMPORT.findall(text):
            rel = os.path.normpath(os.path.join(os.path.dirname(name), target)).replace(
                os.sep, "/"
            )
            if (
                rel in known
                and rel not in seen
                and not any(fnmatch.fnmatch(rel, pat) for pat in exclude)
            ):
                seen.add(rel)
                found.setdefault(rel, {"class": "doc"})["load"] = "auto"
                queue.append(rel)
    for name, row in found.items():
        row["bytes"], row["lines"] = text_stat(Path(repo) / name)
    return found


def cmd_inventory(args):
    repo = repo_root(args.repo)
    found = classify(list_files(repo), repo, args.include, args.exclude)
    rows = sorted(
        found.items(),
        key=lambda kv: (CLASS_ORDER.index(kv[1]["class"]), -kv[1]["bytes"], kv[0]),
    )
    totals = {}
    for _, row in rows:
        bucket = totals.setdefault(row["class"], {"files": 0, "bytes": 0})
        bucket["files"] += 1
        bucket["bytes"] += row["bytes"]
    auto_bytes = sum(r["bytes"] for _, r in rows if r["load"] == "auto")
    if args.json:
        print(
            json.dumps(
                {
                    "files": [dict(row, path=name) for name, row in rows],
                    "totals": totals,
                    "auto_bytes": auto_bytes,
                },
                indent=2,
            )
        )
        return
    print("class\tload\tbytes\tlines\tpath")
    for name, row in rows:
        print(
            "%s\t%s\t%d\t%d\t%s"
            % (row["class"], row["load"], row["bytes"], row["lines"], name)
        )
    for cls in CLASS_ORDER:
        if cls in totals:
            print(
                "# %s: %d files, %d bytes"
                % (cls, totals[cls]["files"], totals[cls]["bytes"])
            )
    print(
        "# total: %d files, %d bytes; loaded on every run (auto): %d bytes"
        % (len(rows), sum(t["bytes"] for t in totals.values()), auto_bytes)
    )
    if not rows:
        print(
            "# no agent-facing text found; pass --include GLOB for files kept in other places"
        )


# ---------------------------------------------------------------- prereg


def validate_prereg(prereg, work, repo, tracked, found):
    def need(cond, message):
        if not cond:
            die("prereg.json: " + message)

    root = Path(work).resolve()

    def inside(rel):
        """A relative path with no '..' segment that resolves under --work (symlinks followed)."""
        rel = str(rel)
        if not rel or os.path.isabs(rel) or ".." in Path(rel).parts:
            return False
        resolved = (root / rel).resolve()
        return resolved == root or root in resolved.parents

    need(isinstance(prereg, dict), "top level must be an object")
    for key in ("agent_model", "judge_model"):
        need(
            isinstance(prereg.get(key), str) and prereg[key].strip(),
            "'%s' must be a non-empty string" % key,
        )
    need(
        prereg["agent_model"] != prereg["judge_model"],
        "'judge_model' must differ from 'agent_model' (%s): the judge is a separate model"
        % prereg["agent_model"],
    )
    need(
        isinstance(prereg.get("replicates"), int)
        and prereg["replicates"] >= MIN_VALID_RUNS,
        "'replicates' must be an integer of at least %d" % MIN_VALID_RUNS,
    )
    need(
        isinstance(prereg.get("margin"), (int, float)) and prereg["margin"] > 0,
        "'margin' must be a number above 0 (the prune rule's minimum median gain)",
    )
    for key in ("probe_points", "judge_points"):
        need(
            isinstance(prereg.get(key), (int, float)) and prereg[key] > 0,
            "'%s' must be a number above 0: runs are graded by probes and by the judge"
            % key,
        )
    text = prereg.get("text")
    need(
        isinstance(text, list) and text and all(isinstance(t, str) for t in text),
        "'text' must be a non-empty list of repo-relative paths (the confirmed inventory)",
    )
    missing = [t for t in text if t not in tracked]
    need(not missing, "'text' names paths not tracked at HEAD: %s" % ", ".join(missing))
    excluded = prereg.get("excluded", [])
    need(
        isinstance(excluded, list) and all(isinstance(g, str) for g in excluded),
        "'excluded' must be a list of globs",
    )
    loose = sorted(
        p
        for p in found
        if p not in text and not any(fnmatch.fnmatch(p, g) for g in excluded)
    )
    need(
        not loose,
        "the inventory lists agent text that is neither in 'text' nor matched by 'excluded', so it "
        "would sit unmeasured in every condition: %s" % ", ".join(loose),
    )
    conds = prereg.get("conditions")
    need(
        isinstance(conds, dict) and sorted(conds) == list(CONDITIONS),
        "'conditions' must have exactly the keys A, B, C",
    )
    sizes = {}
    for label in CONDITIONS:
        spec = conds[label]
        need(isinstance(spec, dict), "conditions.%s must be an object" % label)
        remove, replace = spec.get("remove", []), spec.get("replace", {})
        need(
            isinstance(remove, list) and isinstance(replace, dict),
            "conditions.%s needs 'remove' (a list) and 'replace' (an object)" % label,
        )
        stray = [p for p in list(remove) + list(replace) if p not in text]
        need(
            not stray,
            "conditions.%s changes paths outside 'text', so the conditions would differ in more "
            "than the text under test: %s" % (label, ", ".join(stray)),
        )
        both = sorted(set(remove) & set(replace))
        need(
            not both,
            "conditions.%s both removes and replaces: %s" % (label, ", ".join(both)),
        )
        size = 0
        for path in text:
            if path in remove:
                continue
            if path in replace:
                source = Path(work) / str(replace[path])
                need(
                    inside(replace[path]) and source.is_file(),
                    "conditions.%s.replace['%s'] points to %s, which is not a file under --work"
                    % (label, path, source),
                )
                size += source.stat().st_size
            else:
                size += text_stat(Path(repo) / path)[0]
        sizes[label] = size
    need(
        not conds["A"].get("remove") and not conds["A"].get("replace"),
        "conditions.A must leave the text unchanged (it is the full current set)",
    )
    kept = [p for p in text if p not in conds["C"].get("remove", [])]
    extra = [
        p
        for p in kept
        if found.get(p, {}).get("load") != "auto" or found[p]["class"] == "rule"
    ]
    need(
        not extra,
        "conditions.C keeps %s, which is not a root instruction file. C is the minimal root "
        "only: remove every skill, rule file and other doc." % ", ".join(extra),
    )
    lines = sum(
        len(
            (Path(work) / str(conds["C"]["replace"][p]))
            .read_text(encoding="utf-8", errors="replace")
            .splitlines()
        )
        if p in conds["C"].get("replace", {})
        else text_stat(Path(repo) / p)[1]
        for p in kept
    )
    need(
        lines <= 15,
        "conditions.C keeps %d lines of root instructions; the minimal root is at most 15"
        % lines,
    )
    need(
        sizes["A"] > sizes["B"] > sizes["C"],
        "text bytes must shrink A > B > C, got A=%d B=%d C=%d"
        % (sizes["A"], sizes["B"], sizes["C"]),
    )
    tasks = prereg.get("tasks")
    need(
        isinstance(tasks, list) and 1 <= len(tasks) <= 2,
        "'tasks' must list 1 or 2 tasks",
    )
    ids = set()
    for task in tasks:
        need(isinstance(task, dict), "each task must be an object")
        tid = task.get("id")
        need(
            isinstance(tid, str)
            and re.match(r"^[a-z0-9][a-z0-9-]*$", tid)
            and tid not in ids,
            "each task needs a unique 'id' of lowercase letters, digits and hyphens",
        )
        ids.add(tid)
        prompt = Path(work) / str(task.get("prompt_file", ""))
        need(
            inside(task.get("prompt_file", ""))
            and prompt.is_file()
            and prompt.read_text(encoding="utf-8").strip(),
            "task %s: 'prompt_file' must be a non-empty file under --work, got %s"
            % (tid, prompt),
        )
        rubric = task.get("rubric")
        need(
            isinstance(rubric, list)
            and rubric
            and all(
                isinstance(r, dict)
                and isinstance(r.get("criterion"), str)
                and r["criterion"].strip()
                and isinstance(r.get("points"), (int, float))
                and r["points"] > 0
                for r in rubric
            ),
            "task %s: 'rubric' must list objects with a 'criterion' and 'points' above 0"
            % tid,
        )
        need(
            len({r["criterion"] for r in rubric}) == len(rubric),
            "task %s: rubric criteria must be unique" % tid,
        )
        total = sum(r["points"] for r in rubric)
        need(
            abs(total - prereg["judge_points"]) < 1e-9,
            "task %s: rubric points sum to %s, but 'judge_points' is %s"
            % (tid, total, prereg["judge_points"]),
        )
        probes = task.get("probes")
        need(
            isinstance(probes, list)
            and len(probes) >= 2
            and all(
                isinstance(p, dict)
                and isinstance(p.get("id"), str)
                and p["id"].strip()
                and isinstance(p.get("cmd"), str)
                and p["cmd"].strip()
                for p in probes
            ),
            "task %s: 'probes' must list at least 2 objects with an 'id' and a 'cmd'"
            % tid,
        )
        need(
            len({p["id"] for p in probes}) == len(probes),
            "task %s: probe ids must be unique" % tid,
        )
        artifacts = task.get("artifacts", [])
        need(
            isinstance(artifacts, list) and all(isinstance(g, str) for g in artifacts),
            "task %s: 'artifacts' must be a list of globs" % tid,
        )
        bad = [
            g for g in artifacts if not g or os.path.isabs(g) or ".." in Path(g).parts
        ]
        need(
            not bad,
            "task %s: 'artifacts' globs must stay inside the run copy (relative, no '..'): %s"
            % (tid, ", ".join(bad)),
        )
        if task.get("revert"):
            proc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "rev-parse",
                    "--verify",
                    "-q",
                    str(task["revert"]) + "^{commit}",
                ],
                capture_output=True,
                text=True,
            )
            need(
                proc.returncode == 0,
                "task %s: 'revert' %s is not a commit in this repository"
                % (tid, task["revert"]),
            )
    return sizes


# ---------------------------------------------------------------- conditions


def build_run(repo, work, prereg, tracked, task, label, run_dir):
    target = run_dir / "repo"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    target.mkdir(parents=True)
    for name in tracked:
        source, dest = Path(repo) / name, target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source.is_symlink():
            os.symlink(os.readlink(source), dest)
        elif source.is_file():
            shutil.copy2(source, dest)
    git(target, "init", "-q", "-b", "main")
    if task.get("revert"):
        sha = str(task["revert"])
        patch = subprocess.run(
            ["git", "-C", str(repo), "diff", "--binary", sha, sha + "~1"],
            capture_output=True,
        )
        if patch.returncode != 0:
            die(
                "task %s: cannot build the reverse patch of %s: %s"
                % (task["id"], sha, patch.stderr.decode().strip())
            )
        applied = subprocess.run(
            ["git", "-C", str(target), "apply", "--whitespace=nowarn", "-"],
            input=patch.stdout,
            capture_output=True,
        )
        if applied.returncode != 0:
            reason = (
                applied.stderr.decode().strip().splitlines() or ["git apply failed"]
            )[0]
            die(
                "task %s: commit %s does not revert cleanly at HEAD (%s). Pick a task whose change still "
                "reverts, or describe a change that is not implemented yet and drop 'revert'."
                % (task["id"], sha, reason)
            )
    spec = prereg["conditions"][label]
    for path in spec.get("remove", []):
        if (target / path).exists() or (target / path).is_symlink():
            (target / path).unlink()
    for path, source in spec.get("replace", {}).items():
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        if (target / path).is_symlink():
            (
                target / path
            ).unlink()  # never write through a link into another text file
        shutil.copyfile(Path(work) / source, target / path)
    git(target, "add", "-A", "-f")
    git(target, *GIT_ID, "commit", "-q", "--allow-empty", "-m", "base")
    (run_dir / "base.txt").write_text(git(target, "rev-parse", "HEAD"))


def cmd_conditions(args):
    repo = repo_root(args.repo)
    work = Path(args.work).resolve()
    if work == repo or repo in work.parents:
        die(
            "--work %s is inside the repository. Use a directory outside it, so no run can read another "
            "run or the key." % work
        )
    if git(repo, "status", "--porcelain").strip():
        die(
            "the working tree of %s has uncommitted changes. Commit or stash them first: every condition "
            "is exported from HEAD." % repo
        )
    tracked = list_files(repo, tracked_only=True)
    prereg_path = work / "prereg.json"
    prereg = load_json(prereg_path, "prereg.json")
    found = classify(tracked, repo)
    sizes = validate_prereg(prereg, work, repo, set(tracked), found)
    if args.check:
        print("registration is valid; nothing was built or frozen")
        print(
            "text bytes per condition: A=%d B=%d C=%d"
            % (sizes["A"], sizes["B"], sizes["C"])
        )
        print(
            "runs to build: %d (%d task(s) x 3 conditions x %d replicates)"
            % (
                len(prereg["tasks"]) * 3 * prereg["replicates"],
                len(prereg["tasks"]),
                prereg["replicates"],
            )
        )
        return
    digest = frozen_digest(work, prereg)
    manifest_path, key_path = work / "manifest.json", work / "key.json"
    tasks = {t["id"]: t for t in prereg["tasks"]}
    if args.reset:
        manifest = load_json(manifest_path, "manifest.json")
        key = load_json(key_path, "key.json")
        verify_frozen(work, prereg, manifest)
        head = git(repo, "rev-parse", "HEAD").strip()
        if head != manifest["base"]:
            die(
                "the repository moved from the registered base %s to %s. Check the base out again before a "
                "reset, so the rebuilt run starts where its siblings did."
                % (manifest["base"][:12], head[:12])
            )
        if args.reset not in key:
            die("--reset %s is not a run id in %s" % (args.reset, key_path))
        row = key[args.reset]
        build_run(
            repo,
            work,
            prereg,
            tracked,
            tasks[row["task"]],
            row["condition"],
            work / "runs" / args.reset,
        )
        print(
            "reset %s: fresh export; its transcript, patch and probe result are removed"
            % args.reset
        )
        return
    if manifest_path.exists():
        die(
            "%s already holds built runs. Rebuild one run with --reset ID, or use a new --work."
            % work
        )
    temp = Path(tempfile.gettempdir()).resolve()
    if temp in work.parents or str(work).startswith(
        ("/tmp/", "/private/tmp/", "/var/folders/")
    ):
        print(
            "Warning: --work is under the system temp directory. Some agent CLIs do not load project "
            "instructions there; the isolation preflight shows whether this one does.",
            file=sys.stderr,
        )
    key = {}
    for task in prereg["tasks"]:
        for label in CONDITIONS:
            for replicate in range(1, prereg["replicates"] + 1):
                run_id = "r-" + secrets.token_hex(3)
                while run_id in key:
                    run_id = "r-" + secrets.token_hex(3)
                key[run_id] = {
                    "task": task["id"],
                    "condition": label,
                    "replicate": replicate,
                }
    runs = []
    for run_id in sorted(key):  # the ids are random, so this order carries no condition
        row = key[run_id]
        build_run(
            repo,
            work,
            prereg,
            tracked,
            tasks[row["task"]],
            row["condition"],
            work / "runs" / run_id,
        )
        runs.append(
            {
                "id": run_id,
                "task": row["task"],
                "repo": str(work / "runs" / run_id / "repo"),
                "prompt": str(work / tasks[row["task"]]["prompt_file"]),
                "transcript": str(work / "runs" / run_id / "transcript.jsonl"),
            }
        )
    manifest = {
        "frozen_sha256": digest,
        "base": git(repo, "rev-parse", "HEAD").strip(),
        "repo": str(repo),
        "remote_slug": remote_slug(repo),
        "runs": runs,
        "text": prereg["text"],
        "text_bytes": sizes,
        "auto": sorted(
            p for p in prereg["text"] if found.get(p, {}).get("load") == "auto"
        ),
        "bytes": {p: text_stat(Path(repo) / p)[0] for p in prereg["text"]},
    }
    write_json(manifest_path, manifest)
    write_json(key_path, key)
    with open(work / "runs.tsv", "w", encoding="utf-8") as handle:
        handle.write("id\ttask\trepo\tprompt\ttranscript\n")
        for run in runs:
            handle.write(
                "\t".join(
                    run[k] for k in ("id", "task", "repo", "prompt", "transcript")
                )
                + "\n"
            )
    baseline_probes(repo, work, prereg, tracked)
    print(
        "built %d runs (%d task(s) x 3 conditions x %d replicates) under %s"
        % (len(runs), len(tasks), prereg["replicates"], work / "runs")
    )
    print(
        "text bytes per condition: A=%d B=%d C=%d"
        % (sizes["A"], sizes["B"], sizes["C"])
    )
    print(
        "registration frozen (prereg.json, tasks/, minimal/, probes/): sha256 %s"
        % digest
    )
    print("launch list: %s (run ids carry no condition)" % (work / "runs.tsv"))


def baseline_probes(repo, work, prereg, tracked):
    """Probe one untouched copy per task and condition, so a probe that a condition alone breaks is known
    before any agent runs. Writes baseline.json; the copies are removed."""
    root, tasks, induced, everywhere = work / "baseline", {}, [], []
    for task in prereg["tasks"]:
        passed, reasons = tasks.setdefault(task["id"], {}), {}
        for label in CONDITIONS:
            build_run(
                repo, work, prereg, tracked, task, label, root / task["id"] / label
            )
            results = run_probes(
                task["probes"], root / task["id"] / label / "repo", PROBE_TIMEOUT
            )
            passed[label] = {r["id"]: r["passed"] for r in results}
            reasons[label] = {r["id"]: r["reason"] for r in results}
        for probe in task["probes"]:
            failing = [label for label in CONDITIONS if not passed[label][probe["id"]]]
            if len(failing) == len(CONDITIONS):
                # Expected for a task not yet done, but a compile error here fails every run alike.
                reason = reasons[CONDITIONS[0]][probe["id"]]
                everywhere.append(
                    {"task": task["id"], "probe": probe["id"], "reason": reason}
                )
                print(
                    "Note: probe '%s' of task %s fails on the untouched copy of every condition: %s. "
                    "If that is a compiler, import or setup error and not a failed assertion, no run can "
                    "pass it for the task's reason: rescope it (Register item 2) in a new --work."
                    % (probe["id"], task["id"], reason),
                    file=sys.stderr,
                )
            if 0 < len(failing) < len(CONDITIONS):
                induced.append(
                    {"task": task["id"], "probe": probe["id"], "conditions": failing}
                )
                print(
                    "Warning: probe '%s' of task %s fails on the untouched copy of %s but passes on %s, so its "
                    "failures there come from the condition, not the agent. No agent has run yet: to rescope it, "
                    "register again in a new --work. Otherwise the scorecard reports them apart."
                    % (
                        probe["id"],
                        task["id"],
                        ", ".join(failing),
                        ", ".join(cond for cond in CONDITIONS if cond not in failing),
                    ),
                    file=sys.stderr,
                )
    if root.exists():
        shutil.rmtree(root)
    write_json(
        work / "baseline.json",
        {"tasks": tasks, "induced": induced, "fails_everywhere": everywhere},
    )


def present_in(prereg, label):
    removed = prereg["conditions"][label].get("remove", [])
    return [p for p in prereg["text"] if p not in removed]


def load_run_state(work):
    work = Path(work).resolve()
    prereg = load_json(work / "prereg.json", "prereg.json")
    manifest = load_json(work / "manifest.json", "manifest.json")
    key = load_json(work / "key.json", "key.json")
    return work, prereg, manifest, key


def excluded_runs(work):
    path = work / "opens.json"
    return (
        set(load_json(path, "opens.json").get("excluded", []))
        if path.exists()
        else set()
    )


# ---------------------------------------------------------------- opens

WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
PATH_KEYS = ("file_path", "path", "notebook_path")
TOKEN = re.compile(r"[^\s\"'\x60;|&<>()=]+")
FILTER = re.compile(
    r"--[\w-]+=\S+|-i?name\s+\S+"
)  # a filter pattern is not a file argument
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([\w.-]+)\1")
NETWORK = re.compile(
    r"(?<![\w-])(gh|curl|wget|git\s+(clone|fetch|pull|remote|ls-remote))(?![\w-])|https?://"
)
HOME_VARS = ("${HOME}", "$HOME")


def strings_in(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)


def read_transcript(path):
    """Parse a Claude Code stream-json transcript: (tool calls, init event, result event), or None if absent."""
    if not Path(path).is_file():
        return None
    calls, init, result, failed, known = [], None, None, set(), 0
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        known += kind in ("system", "assistant", "user", "result")
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        blocks = (
            message.get("content") if isinstance(message.get("content"), list) else []
        )
        if kind == "system" and event.get("subtype") == "init":
            init = event
        elif kind == "assistant":
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    payload = block.get("input")
                    calls.append(
                        {
                            "id": block.get("id"),
                            "name": str(block.get("name", "")),
                            "input": payload
                            if isinstance(payload, dict)
                            else {"value": payload},
                        }
                    )
        elif kind == "user":
            for block in blocks:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "tool_result"
                    and block.get("is_error")
                ):
                    failed.add(block.get("tool_use_id"))
        elif kind == "result":
            result = event
    for call in calls:
        call["failed"] = call["id"] is not None and call["id"] in failed
    if not known:
        return [], None, {"unreadable": True}
    return calls, init, result


def inside(path, root):
    return path == root or path.startswith(root + os.sep)


def glob_match(path, pattern):
    """Shell-style match: * and ? stay inside one directory, ** crosses directories."""
    if not re.search(r"[A-Za-z0-9]", pattern):
        return False  # a bare * (a heredoc, arithmetic) names no file
    parts = re.split(r"(\*\*|\*|\?)", pattern)
    regex = "".join(
        {"**": ".*", "*": "[^/]*", "?": "[^/]"}.get(part) or re.escape(part)
        for part in parts
    )
    return re.fullmatch(regex, path) is not None


def named_text(call, local, tokens, text, base_count):
    """Text paths one tool call names: by path, by file name after a cd, by glob, or as a skill."""
    hit = set()
    plain = FILTER.sub(" ", local)
    globs = [t for t in TOKEN.findall(plain) if "*" in t or "?" in t]
    for path in text:
        base, parent = os.path.basename(path), os.path.basename(os.path.dirname(path))
        if re.search(r"(?<![\w./-])" + re.escape(path) + r"(?![\w/-])", local):
            hit.add(path)
        elif (
            call["name"] not in WRITE_TOOLS
            and base in tokens
            and (
                base_count[base] == 1
                or any(t == parent or t.endswith("/" + parent) for t in tokens)
            )
        ):
            hit.add(path)
        elif any(glob_match(path, g) for g in globs):
            hit.add(path)
    if call["name"] == "Skill":
        skill = str(
            call["input"].get("skill") or call["input"].get("name") or ""
        ).rsplit(":", 1)[-1]
        if skill:
            hit.update(
                p
                for p in text
                if ("/" + p).endswith(
                    ("/skills/%s/SKILL.md" % skill, "/commands/%s.md" % skill)
                )
            )
    return hit


def split_shell(line):
    """Top-level pieces of a shell line, cut at &&, ||, ;, | and newlines outside quotes and parentheses.
    A piece that is a whole ( ... ) subshell comes back as ("group", inner text), any other as ("cmd", text)."""
    pieces, buf, depth, quote, i = [], [], 0, "", 0

    def cut():
        text = "".join(buf).strip()
        buf.clear()
        if text.startswith("(") and text.endswith(")"):
            pieces.append(("group", text[1:-1]))
        elif text:
            pieces.append(("cmd", text))

    while i < len(line):
        ch = line[i]
        if ch == "\\" and quote != "'":
            buf.append(line[i : i + 2])
            i += 2
            continue
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        elif depth == 0 and (line.startswith(("&&", "||"), i) or ch in ";|\n"):
            cut()
            i += 2 if line.startswith(("&&", "||"), i) else 1
            continue
        buf.append(ch)
        i += 1
    cut()
    return pieces


def cd_target(piece):
    """The directory a piece that starts with cd moves to, or None when it is no cd or cannot be read."""
    try:
        words = shlex.split(piece)
    except ValueError:
        return None
    if not words or words[0] != "cd":
        return None
    args = [w for w in words[1:] if w != "--" and not re.fullmatch(r"-[LPe@]+", w)]
    if not args:
        return os.path.expanduser("~")
    if args[0] == "-" or "$" in args[0] or "\x60" in args[0]:
        return None  # the previous or a variable directory: keep the last known one
    return os.path.expanduser(args[0])


def shell_steps(command, cwd):
    """(text, working directory) for each piece of a Bash command, and the directory the shell ends in.

    Claude Code's Bash tool keeps its directory between calls, so a cd persists into later pieces and
    calls. A cd inside ( ... ), $( ... ) or a heredoc body does not move it, and neither does a cd
    into a directory that does not exist."""
    lines, bodies, pending = [], [], []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            else:
                bodies[-1].append(line)
            continue
        lines.append(line)
        pending = [m.group(2) for m in HEREDOC.finditer(line)]
        if pending:
            bodies.append([])
            lines.append("\0%d" % (len(bodies) - 1))
    steps = []

    def walk(text, here):
        for kind, piece in split_shell(text):
            if kind == "group":
                walk(piece, here)
                continue
            if re.fullmatch(r"\0\d+", piece):
                steps.append(("\n".join(bodies[int(piece[1:])]), here))
                continue
            steps.append(
                (
                    re.sub(
                        r"\0(\d+)", lambda m: "\n".join(bodies[int(m.group(1))]), piece
                    ),
                    here,
                )
            )
            target = cd_target(piece)
            if target is not None and os.path.isdir(os.path.join(here, target)):
                here = os.path.realpath(os.path.join(here, target))
        return here

    return steps, walk("\n".join(lines), cwd)


def env_count(init, key):
    """Entries of one init list. Plugins that ship with the CLI (a source ending in @builtin) load in some
    runs and not others, so they are left out: they are no part of the user's setup."""
    value = init.get(key)
    entries = (
        value
        if isinstance(value, list)
        else [list(kv) for kv in value.items()]
        if isinstance(value, dict)
        else []
    )
    if key == "plugins":
        entries = [
            e for e in entries if not any(s.endswith("@builtin") for s in strings_in(e))
        ]
    return len(entries)


def audit_run(run, row, prereg, manifest, work, home_dirs):
    parsed = read_transcript(run["transcript"])
    out = {
        "status": "ok",
        "leaks": [],
        "opened": [],
        "searched": [],
        "sought": [],
        "init": {},
        "calls": 0,
        "broad": 0,
        "failed": 0,
    }
    if parsed is None:
        out["status"] = "missing"
        return out
    calls, init, result = parsed
    if result is None:
        out["status"] = "incomplete"
    elif result.get("unreadable"):
        out["status"] = "unreadable"  # not a stream-json transcript at all
        return out
    elif result.get("is_error"):
        out["status"] = "errored"
    if init:
        out["init"] = {
            k: env_count(init, k) for k in ("skills", "plugins", "mcp_servers")
        }
    repo_dir = os.path.realpath(run["repo"])
    start = (
        os.path.realpath(init["cwd"])
        if init and isinstance(init.get("cwd"), str)
        else repo_dir
    )
    cwd = (
        start if inside(start, repo_dir) else repo_dir
    )  # the Bash working directory, kept across calls
    roots = sorted({repo_dir, str(run["repo"])}, key=len, reverse=True)
    present = set(present_in(prereg, row["condition"]))
    text, home = manifest["text"], os.path.expanduser("~")
    base_count = {}
    for path in text:
        base_count[os.path.basename(path)] = (
            base_count.get(os.path.basename(path), 0) + 1
        )
    origins = sorted(
        {os.path.realpath(manifest["repo"]), manifest["repo"]}, key=len, reverse=True
    )
    own = "/runs/%s/repo" % run["id"]
    opened, searched, sought, leaks, broad = set(), set(), set(), set(), 0

    def check_path(name, raw, full):
        if inside(full, repo_dir):
            return
        if any(inside(full, o) for o in origins) or inside(full, str(work)):
            leaks.add("%s reached %s" % (name, raw))
        elif any(inside(full, h) for h in home_dirs) and (
            any(part in full + "/" for part in HOME_TEXT_PARTS)
            or os.path.basename(full).lower() in ROOT_NAMES
        ):
            leaks.add("%s reached user-level agent text %s" % (name, raw))

    for call in calls:
        name, payload = call["name"], call["input"]
        fields = [str(payload[k]) for k in PATH_KEYS if isinstance(payload.get(k), str)]
        texts = fields if name in WRITE_TOOLS else list(strings_in(payload))
        for var in HOME_VARS:
            texts = [t.replace(var, home) for t in texts]
        blob = "\n".join(texts)
        local = blob
        for root in roots:
            local = local.replace(root + "/", "")
        local = re.sub(r"(?<![\w.])\./", "", local)
        pieces = [
            (t, repo_dir) for t in texts
        ]  # (text, the directory its relative paths start from)
        if name == "Bash" and isinstance(payload.get("command"), str):
            command = payload["command"]
            for var in HOME_VARS:
                command = command.replace(var, home)
            steps, cwd = shell_steps(command, cwd)
            if not inside(cwd, repo_dir):
                cwd = repo_dir  # Claude Code resets a shell that left the project directory
            rest = list(
                strings_in({k: v for k, v in payload.items() if k != "command"})
            )
            for var in HOME_VARS:
                rest = [t.replace(var, home) for t in rest]
            pieces = steps + [(t, repo_dir) for t in rest]
            resolved = []  # paths a piece names relative to the directory it ran in, as copy-relative paths
            for piece, base in steps:
                for token in TOKEN.findall(FILTER.sub(" ", piece)):
                    if token.startswith(("/", "~", "-", "$")) or (
                        base == repo_dir and ".." not in token.split("/")
                    ):
                        continue
                    full = os.path.normpath(os.path.join(base, token))
                    if not inside(full, repo_dir):
                        check_path(
                            name, os.path.realpath(full), os.path.realpath(full)
                        )  # a cd that left the copy
                    elif full != repo_dir:
                        resolved.append(
                            os.path.relpath(full, repo_dir).replace(os.sep, "/")
                        )
            local += "\n" + "\n".join(resolved)
        tokens = set(TOKEN.findall(local))
        dead = (
            call["failed"] and name != "Bash"
        )  # a failed shell line may still have printed files
        for path in named_text(call, local, tokens, text, base_count):
            if path not in present:
                sought.add(path)
            elif not dead:
                opened.add(path)
        if call["failed"]:
            out["failed"] += 1
        if dead:
            continue
        if name == "Grep":
            base = str(payload.get("path") or repo_dir)
            base = os.path.realpath(
                base if os.path.isabs(base) else os.path.join(repo_dir, base)
            )
            rel = (
                ""
                if base == repo_dir
                else os.path.relpath(base, repo_dir).replace(os.sep, "/")
            )
            if not rel.startswith(".."):
                searched.update(
                    p for p in present if not rel or p == rel or p.startswith(rel + "/")
                )
        if name == "Bash" and BROAD_READ.search(blob):
            broad += 1
        for (
            raw
        ) in fields:  # a whole path field, so a path with spaces is still one path
            full = os.path.expanduser(raw)
            check_path(
                name,
                raw,
                os.path.realpath(
                    full if os.path.isabs(full) else os.path.join(repo_dir, full)
                ),
            )
        if name in WRITE_TOOLS:
            continue
        for chunk in texts:
            for origin in origins:
                if re.search(re.escape(origin) + r"(?![\w.-])", chunk):
                    leaks.add("%s reached %s" % (name, origin))
            for match in re.finditer(
                re.escape(str(work)) + r"(/[^\s\"'\x60;|&<>()]*)?", chunk
            ):
                tail = match.group(1) or ""
                if not (tail == own or tail.startswith(own + "/")):
                    leaks.add("%s reached %s" % (name, match.group(0)))
            for raw in ABS_PATH.findall(chunk):
                check_path(
                    name, raw, os.path.realpath(os.path.expanduser(raw.rstrip(".,:")))
                )
        for chunk, base in pieces:
            for token in TOKEN.findall(chunk):
                if token == ".." or token.startswith("../") or "/../" in token:  # nosec B105
                    stem = re.split(r"[*?\[]", token)[0]
                    if not inside(os.path.realpath(os.path.join(base, stem)), repo_dir):
                        leaks.add("%s left the run directory with %s" % (name, token))
        slug = manifest.get("remote_slug")
        if (
            slug
            and slug.lower() in blob.lower()
            and (
                name in ("WebFetch", "WebSearch")
                or (name == "Bash" and NETWORK.search(blob))
            )
        ):
            leaks.add("%s named the repository's remote %s" % (name, slug))
    out.update(
        opened=sorted(opened),
        searched=sorted(searched - opened),
        sought=sorted(sought),
        leaks=sorted(leaks),
        calls=len(calls),
        broad=broad,
    )
    return out


def cmd_opens(args):
    work, prereg, manifest, key = load_run_state(args.work)
    excluded = excluded_runs(work)
    for run_id in args.exclude:
        if run_id not in key:
            die("--exclude %s is not a run id in %s" % (run_id, work / "key.json"))
        excluded.add(run_id)
    home = os.path.expanduser("~")
    home_dirs = [os.path.realpath(os.path.join(home, d)) for d in HOME_AGENT_DIRS]
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        home_dirs.append(os.path.realpath(os.environ["CLAUDE_CONFIG_DIR"]))
    runs, bad = {}, []
    for run in manifest["runs"]:
        result = audit_run(run, key[run["id"]], prereg, manifest, work, home_dirs)
        runs[run["id"]] = result
        if run["id"] not in excluded and (result["status"] != "ok" or result["leaks"]):
            bad.append(run["id"])
    never, searched_only = [], []
    for path in manifest["text"]:
        if path in manifest["auto"]:
            continue
        holders = [
            r["id"]
            for r in manifest["runs"]
            if r["id"] not in excluded
            and path in present_in(prereg, key[r["id"]]["condition"])
        ]
        if holders and not any(path in runs[i]["opened"] for i in holders):
            never.append(path)
            if any(path in runs[i]["searched"] for i in holders):
                searched_only.append(path)
    write_json(
        work / "opens.json",
        {
            "runs": runs,
            "excluded": sorted(excluded),
            "never_opened": never,
            "searched_only": searched_only,
        },
    )
    print(
        "id\tcondition\tstatus\tcalls\topened\tsearched\tsought\tbroad\tskills\tleaks"
    )
    for run in manifest["runs"]:
        res, row = runs[run["id"]], key[run["id"]]
        status = "excluded" if run["id"] in excluded else res["status"]
        print(
            "%s\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%s"
            % (
                run["id"],
                row["condition"],
                status,
                res["calls"],
                len(res["opened"]),
                len(res["searched"]),
                len(res["sought"]),
                res["broad"],
                res["init"].get("skills", "?"),
                "; ".join(res["leaks"]) or "-",
            )
        )
    for label in CONDITIONS:
        counts = {
            json.dumps(runs[i]["init"], sort_keys=True)
            for i, row in key.items()
            if row["condition"] == label and i not in excluded and runs[i]["init"]
        }
        if len(counts) > 1:
            print(
                "# warning: runs of condition %s started with different skill, plugin or MCP counts, "
                "so they did not share one environment" % label
            )
    print(
        "# never opened by name, glob or skill call in any run that had it (%d): %s"
        % (len(never), ", ".join(never) or "none")
    )
    print(
        "# of those, inside the path of a Grep call (%d): %s"
        % (len(searched_only), ", ".join(searched_only) or "none")
    )
    print(
        "# presumed loaded with the prompt, by file name (auto): %s"
        % (", ".join(manifest["auto"]) or "none")
    )
    print(
        "# 'broad' counts shell calls (rg, grep -r, find, cat with a glob) that can read a file without naming it"
    )
    graded = [i for i in runs if i not in excluded and runs[i]["status"] == "ok"]
    written = [i for i in runs if i not in excluded and runs[i]["status"] != "missing"]
    if written and all(runs[i]["status"] == "unreadable" for i in written):
        print(
            "Error: no transcript is Claude Code stream-json (--output-format stream-json --verbose), so the "
            "leak audit is unverified for this agent CLI: delete nothing on these runs.",
            file=sys.stderr,
        )
        sys.exit(3)
    if bad:
        print(
            "Error: %d run(s) leaked or did not finish: %s. Rebuild each with 'conditions --reset ID' and run "
            "it again, or drop it with 'opens --exclude ID'."
            % (len(bad), ", ".join(bad)),
            file=sys.stderr,
        )
        sys.exit(1)
    if graded and not any(runs[i]["calls"] for i in graded):
        print(
            "Error: the transcripts hold no tool calls this parser reads (Claude Code stream-json with "
            "--verbose). The leak audit is unverified for this agent CLI: delete nothing on these runs.",
            file=sys.stderr,
        )
        sys.exit(3)


# ---------------------------------------------------------------- probe


def snapshot(repo, run_dir, manifest):
    """Save the run's whole change since its base commit as patch.diff. Return an error string, or None."""
    base_file = run_dir / "base.txt"
    base = base_file.read_text().strip() if base_file.exists() else ""
    if not base or git_try(repo, "cat-file", "-e", base + "^{commit}")[0] != 0:
        return "its base commit is gone (the run removed or rewrote its .git)"
    code, _, err = git_try(repo, "add", "-A")
    if code != 0:
        return "git add failed: %s" % err.strip()
    text = set(manifest["text"])
    moved = []  # text under test that the run renamed or copied to a new path
    for line in git(
        repo,
        "diff",
        "--cached",
        "-M",
        "-C",
        "--find-copies-harder",
        "--name-status",
        base,
    ).splitlines():
        parts = line.split("\t")
        if parts[0][:1] in ("R", "C") and len(parts) == 3 and parts[1] in text:
            moved.append(parts[2])
    spec = ["--", "."] + [":(exclude,literal)" + p for p in sorted(text | set(moved))]
    (run_dir / "patch.diff").write_text(
        git(repo, "diff", "--cached", "--no-renames", "--no-color", base, *spec),
        encoding="utf-8",
    )
    touched = sorted(
        n
        for n in git(
            repo, "diff", "--cached", "--no-renames", "--name-only", base
        ).splitlines()
        if n in text
    ) + ["%s (copied or moved from the text under test)" % m for m in moved]
    write_json(run_dir / "text-edits.json", touched)
    return None


def run_probes(probes, repo, timeout):
    results = []
    for probe in probes:
        try:
            # fmt: off
            proc = subprocess.run(probe["cmd"], shell=True, cwd=str(repo), capture_output=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
            # fmt: on
            code, output = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired:
            code, output = 124, "timed out after %ds" % timeout
        results.append(
            {
                "id": probe["id"],
                "exit": code,
                "passed": code == 0,
                "tail": output[-2000:],
                "reason": None if code == 0 else failure_reason(code, output),
            }
        )
    return results


# A compiler diagnostic ("main.c:3:5: error: ...", "error[E0425]: ...") or a raised
# exception ("AssertionError: 3 != 4"): the line that says why a probe failed. Not a pytest
# node id ("TestParseError::test_x PASSED") or an "except ValueError:" line of a shown test.
DIAGNOSTIC = re.compile(
    r"^(?!except\b).*?(?<![\w-])\w*(?:error|exception)(?:\[[^\]]*\])?:(?=\s|$)", re.IGNORECASE
)
# "error" as a word of its own, not inside a name or flag ("test_rejects-error-path", "-Wno-error=x").
ERROR_WORD = re.compile(r"(?<![\w-])error(?![\w=-])", re.IGNORECASE)


def failure_reason(code, output):
    """One line on why a probe failed: the first diagnostic line, else the first line with the
    word error, else the last line. Read from the whole output, since a build prints its compile
    error long before its last line, and a passing test or an echoed flag may mention error first."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for pattern in (DIAGNOSTIC, ERROR_WORD):
        named = next((line for line in lines if pattern.search(line)), None)
        if named:
            return named[:200]
    if lines:
        return lines[-1][:200]
    return "exit %d, no output" % code


def cmd_probe(args):
    work, prereg, manifest, key = load_run_state(args.work)
    verify_frozen(work, prereg, manifest)
    tasks = {t["id"]: t for t in prereg["tasks"]}
    excluded, broken = excluded_runs(work), []
    print("id\tpassed\ttotal\tfailed")
    for run in manifest["runs"]:
        if run["id"] in excluded:
            continue
        repo, run_dir = Path(run["repo"]), Path(run["repo"]).parent
        if not (
            run_dir / "patch.diff"
        ).exists():  # snapshot the agent's work before a probe writes build output
            error = snapshot(repo, run_dir, manifest)
            if error:
                write_json(run_dir / "probe.json", {"error": error})
                broken.append(run["id"])
                print("%s\t-\t-\terror: %s" % (run["id"], error))
                continue
        results = run_probes(tasks[run["task"]]["probes"], repo, args.timeout)
        passed = sum(1 for r in results if r["passed"])
        write_json(
            run_dir / "probe.json",
            {"results": results, "passed": passed, "total": len(results)},
        )
        print(
            "%s\t%d\t%d\t%s"
            % (
                run["id"],
                passed,
                len(results),
                ",".join(r["id"] for r in results if not r["passed"]) or "-",
            )
        )
    if broken:
        print(
            "Error: %d run(s) cannot be graded: %s. Rebuild each with 'conditions --reset ID' and run it again, "
            "or drop it with 'opens --exclude ID'." % (len(broken), ", ".join(broken)),
            file=sys.stderr,
        )
        sys.exit(1)


# ---------------------------------------------------------------- blind


def cmd_blind(args):
    work, prereg, manifest, key = load_run_state(args.work)
    excluded = set(load_json(work / "opens.json", "opens.json").get("excluded", []))
    out = work / "blind"
    if out.exists():
        shutil.rmtree(out)
    shared = [
        (str(work), "<work>"),
        (os.path.realpath(manifest["repo"]), "<origin>"),
        (manifest["repo"], "<origin>"),
        (manifest["base"], "<base>"),
        (manifest["base"][:7], "<base>"),
    ]
    packed = 0
    for task in prereg["tasks"]:
        task_dir = out / task["id"]
        task_dir.mkdir(parents=True)
        rubric = "\n".join(
            "| %s | %s |" % (r["criterion"], r["points"]) for r in task["rubric"]
        )
        (task_dir / "TASK.md").write_text(
            "# Task\n\n%s\n\n# Rubric\n\n| Criterion | Max points |\n|---|---|\n%s\n\n# What to grade\n\n"
            "Each subdirectory is one attempt at the task: `patch.diff` (the changes made) and `artifacts/` "
            "(files the change produced, when there are any). Grade every attempt on every criterion, from "
            "these files only. Write `score.json` in the attempt's directory:\n\n"
            '```json\n{"scores": {"<criterion>": <points from 0 to its max>}, "notes": "<one line>"}\n```\n'
            % (
                (work / task["prompt_file"]).read_text(encoding="utf-8").strip(),
                rubric,
            ),
            encoding="utf-8",
        )
        for run in manifest["runs"]:
            if run["task"] != task["id"] or run["id"] in excluded:
                continue
            run_dir, repo = Path(run["repo"]).parent, Path(run["repo"])
            if not (run_dir / "patch.diff").exists():
                die(
                    "run %s has no patch.diff. Run the probe subcommand before blind."
                    % run["id"]
                )
            patch = "\n".join(
                line
                for line in (run_dir / "patch.diff")
                .read_text(encoding="utf-8")
                .splitlines()
                if not line.startswith("index ")
            )
            needles = (
                [(str(repo), "<repo>"), (os.path.realpath(repo), "<repo>")]
                + shared
                + [(run["id"], "<run>")]
            )
            for needle, label in needles:
                patch = patch.replace(needle, label)
            dest = task_dir / run["id"]
            dest.mkdir()
            (dest / "patch.diff").write_text(patch + "\n", encoding="utf-8")
            for pattern in task.get("artifacts", []):
                for match in sorted(glob.glob(str(repo / pattern), recursive=True)):
                    rel = os.path.relpath(match, repo).replace(os.sep, "/")
                    real = os.path.relpath(
                        os.path.realpath(match), os.path.realpath(repo)
                    )
                    if (
                        real == os.pardir
                        or real.startswith(os.pardir + os.sep)
                        or os.path.isabs(real)
                    ):
                        continue  # never pack a file from outside the run copy (key.json, other runs)
                    if (
                        not os.path.isfile(match)
                        or rel in manifest["text"]
                        or rel.startswith(".git/")
                    ):
                        continue
                    if os.path.getsize(match) > 1_000_000:
                        print(
                            "# skipped artifact over 1 MB: %s in %s" % (rel, run["id"])
                        )
                        continue
                    target = dest / "artifacts" / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        body = Path(match).read_text(encoding="utf-8")
                    except (UnicodeDecodeError, OSError):
                        shutil.copyfile(match, target)  # binary: nothing to scrub
                        continue
                    for needle, label in needles:
                        body = body.replace(needle, label)
                    target.write_text(body, encoding="utf-8")
            packed += 1
    print(
        "judge packet: %s (%d attempts). Give the judge this directory only: never key.json, "
        "manifest.json, runs/ or the transcripts." % (out, packed)
    )


# ---------------------------------------------------------------- score


def cmd_score(args):
    work, prereg, manifest, key = load_run_state(args.work)
    verify_frozen(work, prereg, manifest)
    opens = load_json(work / "opens.json", "opens.json")
    excluded = set(opens.get("excluded", []))
    tasks = {t["id"]: t for t in prereg["tasks"]}
    baseline = (
        load_json(work / "baseline.json", "baseline.json")
        if (work / "baseline.json").exists()
        else None
    )
    induced = {
        (i["task"], i["probe"]): set(i["conditions"])
        for i in (baseline or {}).get("induced", [])
    }
    totals, fails, lost, edits = {}, {}, {}, {}
    for run in manifest["runs"]:
        run_id, row = run["id"], key[run["id"]]
        if run_id in excluded:
            continue
        audit = opens["runs"].get(run_id)
        if not audit or audit["status"] != "ok" or audit["leaks"]:
            die(
                "run %s is not cleared by the leak audit (%s). Reset or exclude it, then run 'opens' again."
                % (
                    run_id,
                    "leaked"
                    if audit and audit["leaks"]
                    else audit["status"]
                    if audit
                    else "not audited",
                )
            )
        run_dir = Path(run["repo"]).parent
        probe = load_json(run_dir / "probe.json", "probe.json")
        if probe.get("error"):
            die(
                "run %s cannot be graded: %s. Reset or exclude it, then run 'opens' and 'probe' again."
                % (run_id, probe["error"])
            )
        score_path = work / "blind" / run["task"] / run_id / "score.json"
        judged = load_json(score_path, "score.json")
        scores = judged.get("scores") if isinstance(judged, dict) else None
        rubric = {r["criterion"]: r["points"] for r in tasks[run["task"]]["rubric"]}
        if not isinstance(scores, dict) or set(scores) != set(rubric):
            die(
                "%s must score exactly the rubric criteria: %s"
                % (score_path, "; ".join(rubric))
            )
        for criterion, points in scores.items():
            if (
                isinstance(points, bool)
                or not isinstance(points, (int, float))
                or not 0 <= points <= rubric[criterion]
            ):
                die(
                    "%s: '%s' must be a number from 0 to %s, got %r"
                    % (score_path, criterion, rubric[criterion], points)
                )
            if points < rubric[criterion] / 2:
                lost.setdefault((run["task"], criterion), []).append(run_id)
        for result in probe["results"]:
            if not result["passed"] and row["condition"] not in induced.get(
                (run["task"], result["id"]), ()
            ):
                fails.setdefault((run["task"], result["id"]), []).append(run_id)
        touched = run_dir / "text-edits.json"
        if touched.exists() and load_json(touched, "text-edits.json"):
            edits[run_id] = load_json(touched, "text-edits.json")
        total = prereg["probe_points"] * probe["passed"] / probe["total"] + sum(
            scores.values()
        )
        totals.setdefault(run["task"], {}).setdefault(row["condition"], []).append(
            [run_id, round(total, 2)]
        )
    medians, short = {}, []
    for tid in tasks:
        for label in CONDITIONS:
            got = [t for _, t in totals.get(tid, {}).get(label, [])]
            if len(got) < MIN_VALID_RUNS:
                short.append(
                    "%s/%s has %d valid run(s), needs %d"
                    % (tid, label, len(got), MIN_VALID_RUNS)
                )
            else:
                medians.setdefault(label, {})[tid] = statistics.median(got)
    overall = {
        label: round(statistics.mean(medians[label].values()), 2)
        for label in CONDITIONS
        if len(medians.get(label, {})) == len(tasks)
    }
    margin, scale = prereg["margin"], prereg["probe_points"] + prereg["judge_points"]
    comparisons, survivor = [], None
    if not short:
        survivor = "C"
        for larger in ("B", "A"):
            delta = round(overall[larger] - overall[survivor], 2)
            kept = delta >= margin
            effect = (
                "helped" if kept else ("hurt" if delta < 0 else "no gain at the margin")
            )
            comparisons.append(
                {
                    "larger": larger,
                    "smaller": survivor,
                    "delta": delta,
                    "kept": kept,
                    "effect": effect,
                }
            )
            if kept:
                survivor = larger
    ceiling = not short and all(overall.get(label, 0) >= scale for label in CONDITIONS)
    delete, replace = [], {}
    if survivor:
        spec = prereg["conditions"][survivor]
        delete = [p for p in prereg["text"] if p in spec.get("remove", [])]
        replace = dict(spec.get("replace", {}))
    recurring = [
        "probe '%s' failed in %d runs of %s" % (pid, len(ids), tid)
        for (tid, pid), ids in sorted(fails.items())
        if len(ids) >= 2
    ] + [
        "criterion '%s' scored under half in %d runs of %s" % (crit, len(ids), tid)
        for (tid, crit), ids in sorted(lost.items())
        if len(ids) >= 2
    ]
    never = opens.get("never_opened", [])
    at_base = [
        {"task": tid, "probe": pid}
        for tid, labels in sorted((baseline or {}).get("tasks", {}).items())
        for pid in labels.get("A", {})
        if not any(labels.get(cond, {}).get(pid) for cond in CONDITIONS)
    ]
    lines = [
        "# Agent-text ablation scorecard",
        "",
        "Registered rule (registration sha256 %s): drop the larger text set unless its score beats the next smaller "
        "surviving set by at least %s of %s points. A run scores %s probe points (share of probes passed) "
        "plus %s judge points. A condition's score is the mean of its per-task medians."
        % (
            manifest["frozen_sha256"][:12],
            margin,
            scale,
            prereg["probe_points"],
            prereg["judge_points"],
        ),
        "",
    ]
    for tid in tasks:
        lines += [
            "## Task %s" % tid,
            "",
            "| Condition | Text bytes | Run totals | Median |",
            "|---|---|---|---|",
        ]
        for label in CONDITIONS:
            got = totals.get(tid, {}).get(label, [])
            median = medians.get(label, {}).get(tid)
            lines.append(
                "| %s | %d | %s | %s |"
                % (
                    label,
                    manifest["text_bytes"][label],
                    ", ".join("%s (%s)" % (t, i) for i, t in got) or "none",
                    "insufficient" if median is None else median,
                )
            )
        lines.append("")
    lines += ["## Verdict", ""]
    if short:
        lines.append(
            "Verdict: insufficient. %s. The rule deletes nothing." % "; ".join(short)
        )
    else:
        for comp in comparisons:
            lines.append(
                "- %s vs %s: %+.2f points, %s. %s"
                % (
                    comp["larger"],
                    comp["smaller"],
                    comp["delta"],
                    comp["effect"],
                    "%s beats %s by the margin." % (comp["larger"], comp["smaller"])
                    if comp["kept"]
                    else "%s does not beat %s by the margin."
                    % (comp["larger"], comp["smaller"]),
                )
            )
        lines += [
            "",
            "Verdict: keep condition %s (scores: %s)."
            % (survivor, ", ".join("%s=%s" % kv for kv in sorted(overall.items()))),
            "",
            "Fails the rule, delete (%d files, %d bytes): %s"
            % (
                len(delete),
                sum(manifest["bytes"][p] for p in delete),
                ", ".join(delete) or "none",
            ),
            "Replace with the registered smaller version: %s"
            % (", ".join(sorted(replace)) or "none"),
        ]
        if ceiling:
            lines += [
                "",
                "Ceiling: every condition's score is the maximum, so this task could not have shown "
                "a gain from any text. Register a harder task before deleting on this result.",
            ]
    lines += [
        "",
        "## Never opened",
        "",
        "Not opened by name, glob or skill call in any run that had it (%d): %s"
        % (len(never), ", ".join(never) or "none"),
        "Of these, still in the kept set: %s"
        % (", ".join(p for p in never if p not in delete) or "none"),
        "",
        "## Condition-induced probe failures",
        "",
    ]
    if baseline is None:
        lines.append(
            "not measured: no baseline.json in --work (built by an older version of this script)"
        )
    else:
        lines += [
            "- probe '%s' of %s fails on the untouched copy of %s, so its failures there are left out of the "
            "recurring failures" % (i["probe"], i["task"], ", ".join(i["conditions"]))
            for i in baseline["induced"]
        ] or ["none"]
        lines.append(
            "Failing on every untouched copy, as expected while the task is undone: %s"
            % (
                ", ".join("%s (%s)" % (b["probe"], b["task"]) for b in at_base)
                or "none"
            )
        )
    lines += [
        "",
        "## Recurring failures (turn each into a test or lint, not prose)",
        "",
    ]
    lines += ["- " + item for item in recurring] or ["none"]
    lines += ["", "## Runs that edited the text under test", ""]
    lines += ["- %s: %s" % (i, ", ".join(p)) for i, p in sorted(edits.items())] or [
        "none"
    ]
    lines += ["", "Excluded runs: %s" % (", ".join(sorted(excluded)) or "none")]
    text = "\n".join(lines) + "\n"
    (work / "scorecard.md").write_text(text, encoding="utf-8")
    write_json(
        work / "scorecard.json",
        {
            "verdict": survivor or "insufficient",
            "scores": overall,
            "comparisons": comparisons,
            "delete": delete,
            "replace": replace,
            "never_opened": never,
            "recurring": recurring,
            "totals": totals,
            "short": short,
            "ceiling": ceiling,
            "condition_induced": baseline["induced"] if baseline else None,
            "fails_at_base": at_base,
        },
    )
    print(text)
    print("scorecard: %s" % (work / "scorecard.md"))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command")
    inv = sub.add_parser("inventory", help="list agent-facing text files (read-only)")
    inv.add_argument("repo", nargs="?", default=".")
    inv.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="GLOB",
        help="also count paths matching GLOB",
    )
    inv.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="leave out paths matching GLOB",
    )
    inv.add_argument("--json", action="store_true")
    inv.set_defaults(func=cmd_inventory)
    con = sub.add_parser(
        "conditions", help="freeze prereg.json and export the run repos"
    )
    con.add_argument("repo", nargs="?", default=".")
    con.add_argument("--work", required=True)
    con.add_argument(
        "--reset", metavar="ID", help="rebuild one run from a fresh export"
    )
    con.add_argument(
        "--check",
        action="store_true",
        help="validate prereg.json only; build and freeze nothing",
    )
    con.set_defaults(func=cmd_conditions)
    ope = sub.add_parser("opens", help="audit transcripts for opened text and leaks")
    ope.add_argument("--work", required=True)
    ope.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="ID",
        help="drop a run from grading",
    )
    ope.set_defaults(func=cmd_opens)
    pro = sub.add_parser("probe", help="snapshot patches and run the probe commands")
    pro.add_argument("--work", required=True)
    pro.add_argument(
        "--timeout",
        type=int,
        default=PROBE_TIMEOUT,
        help="seconds per probe command (default %d)" % PROBE_TIMEOUT,
    )
    pro.set_defaults(func=cmd_probe)
    bli = sub.add_parser("blind", help="write the judge packet")
    bli.add_argument("--work", required=True)
    bli.set_defaults(func=cmd_blind)
    sco = sub.add_parser("score", help="apply the registered prune rule")
    sco.add_argument("--work", required=True)
    sco.set_defaults(func=cmd_score)
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_usage(sys.stderr)
        die(
            "no subcommand given. Use one of: inventory, conditions, opens, probe, blind, score."
        )
    args.func(args)


if __name__ == "__main__":
    main()
