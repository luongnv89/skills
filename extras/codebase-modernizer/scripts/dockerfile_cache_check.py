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
import sys

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "vendor", "target", "dist", "build"}

# Files that may be copied before the dependency install without busting it.
MANIFESTS = [
    "package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", ".yarnrc.yml",
    ".yarnrc", ".npmrc", "pnpm-lock.yaml", "pnpm-workspace.yaml", "bun.lock", "bun.lockb",
    "requirements*.txt", "constraints*.txt", "pyproject.toml", "poetry.lock", "uv.lock",
    "pipfile", "pipfile.lock", "setup.cfg", "go.mod", "go.sum", "gemfile", "gemfile.lock",
    "composer.json", "composer.lock", "cargo.toml", "cargo.lock", "*.csproj", "*.fsproj",
    "*.sln", "packages.lock.json", "nuget.config", "directory.*.props", "pom.xml",
    "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
    "gradle.properties", "gradlew", "gradle", "mix.exs", "mix.lock", ".python-version",
    ".nvmrc", ".tool-versions",
]

INSTALL = re.compile(
    r"(?<![\w-])("
    r"npm\s+(ci|install|i)(\s|$)|pnpm\s+(i|install)(\s|$)|yarn(\s+install)?\s*($|&&|;|\|\||--)"
    r"|bun\s+(i|install)(\s|$)|pip3?\s+install|python3?\s+-m\s+pip\s+install|uv\s+(sync|pip\s+install)"
    r"|poetry\s+install|pipenv\s+(install|sync)|go\s+mod\s+download|bundle\s+install"
    r"|composer\s+install|cargo\s+(build|fetch|install)|dotnet\s+restore"
    r"|mvn\b.*dependency:(go-offline|resolve)|gradlew?\b.*\bdependencies|mix\s+deps\.get"
    r"|apt-get\s+install|apt\s+install|apk\s+add|dnf\s+install|yum\s+install"
    r")",
    re.I,
)
PER_BUILD_ARG = re.compile(
    r"(SHA|COMMIT|REVISION|BUILD_?(DATE|TIME|NUMBER|ID)|TIMESTAMP|GIT_|SOURCE_DATE_EPOCH|CACHEBUST)", re.I
)


def logical_lines(text):
    """Yield (first_line_number, instruction, rest) with continuations and heredocs joined."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    escape = "\\"
    m = re.match(r"#\s*escape\s*=\s*(\S)", lines[0] if lines else "", re.I)
    if m:
        escape = m.group(1)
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
        for delim in re.findall(r"<<-?\s*[\"']?(\w+)[\"']?", joined):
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
    else:
        try:
            args = shlex.split(rest, posix=True)
        except ValueError:
            args = rest.split()
    if any(a.startswith("<<") for a in args):  # inline heredoc file, not context
        return flags, []
    return flags, args[:-1]


def is_manifest(src):
    base = os.path.basename(src.rstrip("/")).lower()
    return any(fnmatch.fnmatch(base, pat) for pat in MANIFESTS)


def is_context_copy(src):
    s = src.strip()
    if re.match(r"^[a-z][a-z0-9+.-]*://|^git@", s, re.I):
        return False  # remote URL, not the build context
    return not is_manifest(s)


def check_dockerfile(path, rel, out):
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    stages = {}  # alias -> "dirty" (a source copy happened) state at end of stage
    dirty = None  # (line, src) of the first source copy in the current stage
    alias = None
    arg_line = None
    in_stage = False
    reported = False
    for line, word, rest in logical_lines(text):
        if word == "FROM":
            if alias is not None:
                stages[alias] = dirty
            toks = rest.split()
            toks = [t for t in toks if not t.startswith("--")]
            base = toks[0].lower() if toks else ""
            alias = toks[2].lower() if len(toks) >= 3 and toks[1].lower() == "as" else f"#{len(stages)}"
            dirty = stages.get(base)  # FROM an earlier stage inherits its copies
            reported = False
            arg_line = None
            in_stage = True
            continue
        if word in ("COPY", "ADD"):
            flags, srcs = copy_sources(rest)
            if any(f.startswith("--from") for f in flags):
                continue
            ctx = [s for s in srcs if is_context_copy(s)]
            if ctx and dirty is None:
                dirty = (line, ctx[0])
            continue
        if word == "ARG" and in_stage:
            name = rest.split("=")[0].strip()
            if PER_BUILD_ARG.search(name) and arg_line is None:
                arg_line = (line, name)
            continue
        if word == "ENV" and in_stage and PER_BUILD_ARG.search(rest) and arg_line is None:
            arg_line = (line, rest.split()[0])
            continue
        if word == "RUN":
            cmd = re.sub(r"--mount=\S+|--network=\S+|--security=\S+", "", rest)
            if re.search(r"apt(-get)?\s+update", cmd) and not re.search(r"apt(-get)?\s+install", cmd):
                out.append(f"{rel}:{line}  APT-SPLIT  `apt-get update` without `install` in the same RUN (rule 4)")
            m = INSTALL.search(cmd)
            if m:
                inst = m.group(0).strip()
                if dirty is not None and not reported:
                    rust = " (Rust: the stub-target variant)" if inst.lower().startswith("cargo") else ""
                    out.append(
                        f"{rel}:{dirty[0]}  COPY-BEFORE-INSTALL  copies `{dirty[1]}` before `{inst}` at line {line};"
                        f" every change under it reinstalls (rule 2{rust})"
                    )
                    reported = True
                if arg_line is not None:
                    out.append(
                        f"{rel}:{arg_line[0]}  PER-BUILD-ARG  `{arg_line[1]}` is declared before `{inst}` at line {line};"
                        " a new value reruns it (rule 6)"
                    )
                    arg_line = None
    if alias is not None:
        stages[alias] = dirty
    d = os.path.dirname(path)
    if not (os.path.exists(os.path.join(d, ".dockerignore")) or os.path.exists(path + ".dockerignore")):
        out.append(f"{rel}:1  NO-DOCKERIGNORE  no .dockerignore beside it (assumes the build context is its folder; rule 3)")


def check_workflows(root, out):
    wdir = os.path.join(root, ".github", "workflows")
    if not os.path.isdir(wdir):
        return
    for name in sorted(os.listdir(wdir)):
        if not name.endswith((".yml", ".yaml")):
            continue
        path = os.path.join(wdir, name)
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        text = "\n".join(lines)
        for n, l in enumerate(lines, 1):
            if re.search(r"docker/build-push-action|docker\s+(buildx\s+)?build\b|docker\s+compose\s+build", l):
                if "cache-from" not in text and "--cache-from" not in text:
                    out.append(f".github/workflows/{name}:{n}  CI-NO-CACHE  image build with no cache-from; every run rebuilds every layer")
                break


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    out, found = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in sorted(filenames):
            low = f.lower()
            if low.endswith(".dockerignore"):
                continue
            if low in ("dockerfile", "containerfile") or low.startswith("dockerfile.") or low.endswith(
                (".dockerfile", ".containerfile")
            ):
                found += 1
                p = os.path.join(dirpath, f)
                check_dockerfile(p, os.path.relpath(p, root), out)
    check_workflows(root, out)
    print(f"# {found} Dockerfile(s) checked; {len(out)} finding(s). Heuristic: read each cited line.")
    for line in out:
        print(line)


if __name__ == "__main__":
    main()
