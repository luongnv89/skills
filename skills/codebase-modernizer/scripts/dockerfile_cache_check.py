#!/usr/bin/env python3
"""Read-only Dockerfile layer-cache check (codebase-modernizer `CI` dimension; rules in devops-pipeline references/docker-builds.md).

Usage: dockerfile_cache_check.py [REPO_DIR]   (default: current directory)

Finds Dockerfiles and GitHub workflows under REPO_DIR and prints one line per
finding: `path:line  FINDING-ID  message`. Exit 0 always; it never writes.
Findings are heuristics: read each cited line before reporting it.
"""

import fnmatch
import json
import os
import re
import shlex
import signal
import sys

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "vendor",
    "target",
    "dist",
    "build",
}

# Files that may be copied before the dependency install without busting it.
MANIFESTS = [
    "package.json",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    ".yarnrc.yml",
    ".yarnrc",
    ".npmrc",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "bun.lock",
    "bun.lockb",
    "requirements*.txt",
    "constraints*.txt",
    "pyproject.toml",
    "poetry.lock",
    "uv.lock",
    "pipfile",
    "pipfile.lock",
    "setup.cfg",
    "go.mod",
    "go.sum",
    "gemfile",
    "gemfile.lock",
    "composer.json",
    "composer.lock",
    "cargo.toml",
    "cargo.lock",
    "*.csproj",
    "*.fsproj",
    "*.sln",
    "packages.lock.json",
    "nuget.config",
    "directory.*.props",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "settings.gradle.kts",
    "gradle.properties",
    "gradlew",
    "gradle",
    "mix.exs",
    "mix.lock",
    ".python-version",
    ".nvmrc",
    ".tool-versions",
]

INSTALL = re.compile(
    r"(?<![\w-])("
    r"npm\s+(ci|install|i)(\s|$)|pnpm\s+(i|install)(\s|$)|yarn(\s+install)?\s*($|&&|;|\|\||--)"
    r"|bun\s+(i|install)(\s|$)|pip3?\s+install|python3?\s+-m\s+pip\s+install|uv\s+(sync|pip\s+install)"
    r"|poetry\s+install|pipenv\s+(install|sync)|go\s+mod\s+download|bundle\s+install"
    r"|composer\s+install|cargo\s+(build|fetch|install)|dotnet\s+restore"
    r"|mvn\b[^;&|\n]{0,300}?dependency:(go-offline|resolve)|gradlew?\b[^;&|\n]{0,300}?\bdependencies|mix\s+deps\.get"
    r"|(apt-get|apt|dnf|yum)(?:\s+-\S+){0,20}\s+install|apk(?:\s+-\S+){0,20}\s+add"
    r")",
    re.I,
)
SYSTEM_INSTALL = re.compile(r"(apt-get|apt|apk|dnf|yum)\s", re.I)
# Option tokens (`-y`, `-qq`) may sit between apt-get and its subcommand; at most 20, so no runaway backtracking.
APT_UPDATE = re.compile(r"(?<![\w-])apt(-get)?(?:\s+-\S+){0,20}\s+update")
APT_INSTALL = re.compile(r"(?<![\w-])apt(-get)?(?:\s+-\S+){0,20}\s+install")
MAX_BYTES = 1024 * 1024
PER_BUILD_ARG = re.compile(
    r"(^|_)(SHA|COMMIT(_?SHA)?|REVISION|BUILD_?(DATE|TIME|NUMBER|ID)|TIMESTAMP|SOURCE_DATE_EPOCH|CACHEBUST)(_|$)|^GIT_",
    re.I,
)


def tool_key(inst):
    """The package manager an install line runs (`pip3`, `python -m pip` -> pip; `gradlew` -> gradle)."""
    word = inst.lower().split()[0]
    if word.startswith(("pip", "python")):
        return "pip"
    return "gradle" if word == "gradlew" else word


def install_args(match, cmd):
    """Arguments of an install up to the next command separator, at most 300 chars: bounded work per install."""
    return re.split(r"&&|;|\|\||\n", cmd[match.end() : match.end() + 300], maxsplit=1)[
        0
    ].split()


def project_only(match, cmd, installed):
    """True when an install after the source copy only adds the project to dependencies installed before the copy."""
    inst = match.group(0).strip()
    tool, low, words = tool_key(inst), inst.lower(), install_args(match, cmd)
    if tool not in installed:
        return False
    if tool == "cargo":
        return low.startswith("cargo build")  # the stub build compiled the dependencies
    if tool == "uv" and low.startswith("uv sync"):
        return "uv:partial" in installed  # after uv sync --no-install-project
    if tool == "poetry":
        return (
            "poetry:partial" in installed or "--only-root" in words
        )  # after poetry install --no-root
    if tool in (
        "pip",
        "uv",
    ):  # pip install / uv pip install of the project itself, not the requirements again
        if any(
            w.startswith(("-r", "--requirement", "-c", "--constraint")) for w in words
        ):
            return False
        return any(
            w in (".", "./") or w.startswith(("-e", "--editable", "--no-deps"))
            for w in words
        )
    return False  # npm ci, bundle install, ... again after the copy is a full reinstall


def dependency_tool(match, cmd):
    """tool_key of an install that fetches the project's dependencies, or None (system package, global tool)."""
    inst = match.group(0).strip()
    if SYSTEM_INSTALL.match(inst):
        return None
    words = install_args(match, cmd)
    low = inst.lower()
    if "-g" in words or "--global" in words or low.startswith("cargo install"):
        return None  # a global tool, not the project's dependencies
    if re.match(r"pip|python|uv\s+pip", low) and not any(
        w.startswith(("-r", "--requirement")) for w in words
    ):
        return None  # `pip install <tool>`; only `-r <file>` installs the project's dependencies
    return tool_key(inst)


HEREDOC_SCAN = re.compile(
    r"(\$?\(\()|(\)\))|(?<!<)<<(?!<)-?\s*[\"']?([A-Za-z_]\w*)[\"']?"
)


def heredoc_delims(joined):
    """Heredoc words (<<EOF, <<-'EOF'), skipping shifts inside shell arithmetic such as $((1 << n)). One linear scan."""
    depth, delims = 0, []
    for m in HEREDOC_SCAN.finditer(joined):
        if m.group(1):
            depth += 1
        elif m.group(2):
            depth = max(depth - 1, 0)
        elif depth == 0:
            delims.append(m.group(3))
    return delims


def logical_lines(text):
    """Yield (first_line_number, instruction, rest) with continuations and heredocs joined."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    escape = "\\"
    for head in lines:
        d = re.match(r"#\s*(\w+)\s*=\s*(\S+)", head)
        if not d:
            break
        if d.group(1).lower() == "escape":
            escape = d.group(2)[0]
    i = 0
    while i < len(lines):
        start = i + 1
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        parts = [line]
        while parts[-1].rstrip().endswith(escape) and i + 1 < len(lines):
            parts[-1] = parts[-1].rstrip()[:-1]
            i += 1
            nxt = lines[i]
            if nxt.lstrip().startswith("#"):
                parts.append("")
                continue
            parts.append(nxt)
        joined = " ".join(p.strip() for p in parts)
        # Heredocs: RUN <<EOF ... EOF (also <<-EOF, quoted delimiters).
        for delim in heredoc_delims(joined):
            body = []
            while i + 1 < len(lines):
                i += 1
                if lines[i].strip() == delim:
                    break
                body.append(lines[i].strip())
            joined += " ; " + " ; ".join(body)
        i += 1
        word, _, rest = joined.strip().partition(" ")
        yield start, word.upper(), rest.strip()


def split_words(rest):
    """shlex.split, but linear: shlex grows each token one char at a time (quadratic on one huge token)."""
    if len(rest) > 8192:
        return rest.split()
    try:
        return shlex.split(rest, posix=True)
    except ValueError:
        return rest.split()


def copy_sources(rest):
    """Return (flags, sources) for a COPY/ADD argument string."""
    rest = rest.strip()
    flags = []
    while rest.startswith("--"):
        flag, _, rest = rest.partition(" ")
        flags.append(flag.lower())
        rest = rest.strip()
    if rest.startswith("["):
        try:
            args = json.loads(rest)
        except ValueError:
            args = []
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            args = []
    else:
        args = split_words(rest)
    if any(a.startswith("<<") for a in args):  # inline heredoc file, not context
        return flags, []
    return flags, args[:-1]


MANIFEST_RE = re.compile("|".join(fnmatch.translate(pat) for pat in MANIFESTS))


# Concrete names for testing a glob source: each manifest, with any wildcard filled in.
MANIFEST_NAMES = sorted(
    {p.replace("*", "-dev") for p in MANIFESTS}
    | {p.replace("*", "") for p in MANIFESTS}
)
# A glob that also matches one of these copies source code, not just manifests (e.g. `*`, `*.*`).
SOURCE_NAMES = [
    "main.py",
    "app.py",
    "index.js",
    "index.ts",
    "main.go",
    "main.rs",
    "program.cs",
    "src",
    "app",
    "lib",
    "readme.md",
    "dockerfile",
]


def is_manifest(src):
    base = os.path.basename(src.rstrip("/")).lower()
    if MANIFEST_RE.match(base) is not None:
        return True
    if len(base) > 256 or not any(c in base for c in "*?["):
        return False
    # Glob source (e.g. package*.json): bounded work, about 100 fnmatch calls on a short pattern.
    return any(fnmatch.fnmatchcase(n, base) for n in MANIFEST_NAMES) and not any(
        fnmatch.fnmatchcase(n, base) for n in SOURCE_NAMES
    )


def is_context_copy(src):
    s = src.strip()
    if re.match(r"^[a-z][a-z0-9+.-]*://|^git@", s, re.I):
        return False  # remote URL, not the build context
    return not is_manifest(s)


ANSI = re.compile(
    r"\x1b\][^\x07\x1b]*(\x07|\x1b\\)?|(\x1b\[|\x9b)[0-?]*[ -/]*[@-~]?|\x1b[@-_]?"
)


def clean(text, limit=120):
    """Drop terminal escape sequences and control characters (incl. bidi) from echoed text; paths are not truncated."""
    kept = "".join(
        c for c in ANSI.sub("", str(text)) if c.isprintable() or c == "\u00a0"
    )
    return kept[:limit] if limit else kept


def report_copy(rel, dirty, inst, line, out):
    rust = (
        " (Rust: the stub-target variant)" if inst.lower().startswith("cargo") else ""
    )
    out.append(
        f"{rel}:{dirty[0]}  COPY-BEFORE-INSTALL  copies `{clean(dirty[1])}` before `{clean(inst)}` at line {line};"
        f" every change under it reinstalls (rule 2{rust})"
    )


def check_dockerfile(path, rel, out):
    if os.path.getsize(path) > MAX_BYTES:
        out.append(
            f"{rel}:1  UNREADABLE  larger than {MAX_BYTES // 1024} KiB; read it by hand"
        )
        return
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    stages = {}  # alias -> "dirty" (a source copy happened) state at end of stage
    dirty = None  # (line, src) of the first source copy in the current stage
    alias = None
    pending = []  # per-build ARG/ENV (line, name) not yet reported against any install
    waiting = []  # per-build ARG/ENV reported against a system install, awaiting a language install
    in_stage = False
    installed = (
        set()
    )  # tools that installed dependencies in this stage before its first source copy
    copies = {}  # copy line -> (src, install, install line, is a language install); one finding per copy
    args = {}  # per-build ARG/ENV line -> (name, install, install line, is a language install)
    for line, word, rest in logical_lines(text):
        if word == "FROM":
            if alias is not None:
                stages[alias] = (dirty, installed)
            toks = rest.split()
            toks = [t for t in toks if not t.startswith("--")]
            base = toks[0].lower() if toks else ""
            alias = (
                toks[2].lower()
                if len(toks) >= 3 and toks[1].lower() == "as"
                else f"#{len(stages)}"
            )
            dirty, installed = stages.get(
                base, (None, set())
            )  # FROM an earlier stage inherits its copies
            installed = set(installed)
            pending, waiting = [], []
            in_stage = True
            continue
        if word in ("COPY", "ADD"):
            flags, srcs = copy_sources(rest)
            if any(f.startswith("--from") for f in flags):
                continue
            if dirty is None:  # only the first source copy in a stage matters
                first = next((s for s in srcs if is_context_copy(s)), None)
                if first is not None:
                    dirty = (line, first)
            continue
        if word == "ARG" and in_stage:
            name = rest.split("=")[0].strip()
            if PER_BUILD_ARG.search(name):
                pending.append((line, name))
            continue
        if word == "ENV" and in_stage:
            toks = split_words(rest)
            # `ENV A=1 B=2` names each key; legacy `ENV KEY value` (first word has no `=`) names only that word,
            # even when the value holds an `=`. A quoted value is one token.
            if toks and "=" not in toks[0]:
                names = toks[:1]
            else:
                names = [t.split("=", 1)[0] for t in toks if "=" in t]
            hit = [n for n in names if PER_BUILD_ARG.search(n)]
            if hit:
                pending.append((line, hit[0]))
            continue
        if word == "RUN":
            cmd = re.sub(r"--mount=\S+|--network=\S+|--security=\S+", "", rest)
            if APT_UPDATE.search(cmd) and not APT_INSTALL.search(cmd):
                out.append(
                    f"{rel}:{line}  APT-SPLIT  `apt-get update` without `install` in the same RUN (rule 4)"
                )
            found = list(INSTALL.finditer(cmd))
            installs = [x.group(0).strip() for x in found]
            if installs:
                lang = [x for x in installs if not SYSTEM_INSTALL.match(x)]
                inst = lang[0] if lang else installs[0]
                if dirty is None:
                    for x in found:
                        tool = dependency_tool(x, cmd)
                        if tool:
                            installed.add(tool)
                            words = install_args(x, cmd)
                            if (
                                tool == "uv"
                                and (
                                    "--no-install-project" in words
                                    or "--no-install-workspace" in words
                                )
                            ) or (tool == "poetry" and "--no-root" in words):
                                installed.add(tool + ":partial")
                elif lang and all(
                    project_only(x, cmd, installed)
                    for x in found
                    if not SYSTEM_INSTALL.match(x.group(0).strip())
                ):
                    pass  # two-phase layout: dependencies were installed before the source copy (rule 2)
                else:
                    seen = copies.get(dirty[0])
                    # Prefer the language install (the one the user waits on) over an earlier apt/apk line.
                    if seen is None or (lang and not seen[3]):
                        copies[dirty[0]] = (dirty[1], inst, line, bool(lang))
                # Each ARG is touched at most twice (system install, then language install): linear, not quadratic.
                for arg_no, arg_name in pending + waiting if lang else pending:
                    args[arg_no] = (arg_name, inst, line, bool(lang))
                if lang:
                    waiting = []  # reported against the install the user waits on
                else:
                    waiting.extend(pending)
                pending = []
    for copy_line, (src, inst, inst_line, _) in sorted(copies.items()):
        report_copy(rel, (copy_line, src), inst, inst_line, out)
    for arg_no, (name, inst, inst_line, _) in sorted(args.items()):
        out.append(
            f"{rel}:{arg_no}  PER-BUILD-ARG  `{clean(name)}` is declared before"
            f" `{clean(inst)}` at line {inst_line}; a new value reruns it (rule 6)"
        )
    d = os.path.dirname(path)
    if not (
        os.path.exists(os.path.join(d, ".dockerignore"))
        or os.path.exists(path + ".dockerignore")
    ):
        out.append(
            f"{rel}:1  NO-DOCKERIGNORE  no .dockerignore beside it (assumes the build context is its folder; rule 3)"
        )


def check_workflows(root, out):
    wdir = os.path.join(root, ".github", "workflows")
    real_root = os.path.realpath(root)
    real_wdir = os.path.realpath(wdir)
    if (
        not os.path.isdir(real_wdir)
        or os.path.commonpath([real_wdir, real_root]) != real_root
    ):
        return  # absent, or a symlink out of the repo
    try:
        names = sorted(os.listdir(wdir))
    except OSError as exc:
        out.append(
            f".github/workflows:1  UNREADABLE  {exc.strerror or type(exc).__name__}"
        )
        return
    for name in names:
        if not name.endswith((".yml", ".yaml")):
            continue
        path = os.path.join(wdir, name)
        if not inside_regular_file(path, root):
            continue
        try:
            if os.path.getsize(path) > MAX_BYTES:
                out.append(
                    f".github/workflows/{clean(name, None)}:1  UNREADABLE  larger than {MAX_BYTES // 1024} KiB"
                )
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError as exc:
            out.append(
                f".github/workflows/{clean(name, None)}:1  UNREADABLE  {exc.strerror or type(exc).__name__}"
            )
            continue
        for start, end in step_blocks(lines):
            block = lines[start:end]
            if any("cache-from" in line for line in block):
                continue
            for n, line in enumerate(block, start + 1):
                if BUILD.search(line):
                    out.append(
                        f".github/workflows/{clean(name, None)}:{n}  CI-NO-CACHE  image build with no cache-from; every run rebuilds every layer"
                    )
                    break


BUILD = re.compile(
    r"docker/build-push-action|docker\s+(buildx\s+)?build\b|docker\s+compose\s+build"
)


def step_blocks(lines):
    """Split a workflow into (start, end) line ranges, one per steps: item, so each build step is judged on its own.

    Indentation-based, no YAML parser, one pass. Lines outside any steps list form blocks of their own."""
    bounds, steps_ind, item_ind = [0], None, None
    for n, line in enumerate(lines):
        s = line.lstrip(" ")
        if not s.strip() or s.startswith("#"):
            continue
        i = len(line) - len(s)
        is_item = (
            s.startswith("-")
            and steps_ind is not None
            and i >= steps_ind
            and item_ind in (None, i)
        )
        if (
            steps_ind is not None
            and not is_item
            and (i < steps_ind or (i == steps_ind and not s.startswith("-")))
        ):
            bounds.append(n)  # left the steps list
            steps_ind = item_ind = None
        if re.match(r"steps\s*:\s*(#.*)?$", s):
            bounds.append(n)
            steps_ind, item_ind = i, None
        elif is_item:
            item_ind = i
            bounds.append(n)
    bounds.append(len(lines))
    return [(a, b) for a, b in zip(bounds, bounds[1:]) if a < b]


def inside_regular_file(path, root):
    """A regular file whose real path stays inside root (no symlink out, no FIFO or device)."""
    real = os.path.realpath(path)
    real_root = os.path.realpath(root)
    # Check the boundary first, so a link out of the repo is never even stat-ed.
    return os.path.commonpath([real, real_root]) == real_root and os.path.isfile(real)


def main():
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # `| head` ends the probe quietly
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    out, found = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in sorted(filenames):
            low = f.lower()
            if low.endswith((".dockerignore", ".md")):
                continue
            if (
                low in ("dockerfile", "containerfile")
                or low.startswith(("dockerfile.", "containerfile."))
                or low.endswith((".dockerfile", ".containerfile"))
            ):
                p = os.path.join(dirpath, f)
                if not inside_regular_file(p, root):
                    continue
                found += 1
                try:
                    check_dockerfile(p, clean(os.path.relpath(p, root), None), out)
                except OSError as exc:
                    out.append(
                        f"{clean(os.path.relpath(p, root), None)}:1  UNREADABLE  {exc.strerror or type(exc).__name__}"
                    )
    check_workflows(root, out)
    print(
        f"# {found} Dockerfile(s) checked; {len(out)} finding(s). Heuristic: read each cited line."
    )
    for line in out:
        print(line)


if __name__ == "__main__":
    main()
