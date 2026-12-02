"""Tests for skills/codebase-modernizer/scripts/dockerfile_cache_check.py.

Run: python3 -m unittest discover -s meta/codebase-modernizer/tests -p 'test_*.py' -v
Fixtures: one Dockerfile per case, expected COPY-BEFORE-INSTALL verdict in
fixtures/expected.tsv (flag / ok). The CRLF case is converted at run time so a
git line-ending setting cannot hide it.
"""
import os
import subprocess
try:
    import resource
except ImportError:  # Windows
    resource = None
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPT = ROOT / "skills/codebase-modernizer/scripts/dockerfile_cache_check.py"
FIXTURES = HERE / "fixtures"


def limit_memory():
    """Cap the probe at 512 MiB where the OS allows it, so a regressed guard fails fast instead of exhausting the host."""
    if resource is not None:
        try:
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        except (ValueError, OSError):  # macOS refuses to lower RLIMIT_AS; the 20 s timeout still guards
            pass


def run(repo):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, str(SCRIPT), str(repo)], capture_output=True, text=True, env=env,
                            timeout=20, preexec_fn=limit_memory if resource else None)
    assert result.returncode == 0, result.stderr
    return result.stdout


def repo_with(tmp, files):
    for rel, text in files.items():
        path = Path(tmp) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    return tmp


class FixtureVerdicts(unittest.TestCase):
    def test_copy_before_install_fixtures(self):
        cases = [line.split("\t") for line in (FIXTURES / "expected.tsv").read_text().splitlines() if line.strip()]
        self.assertGreaterEqual(len(cases), 35)
        for name, expected in cases:
            with self.subTest(fixture=name), tempfile.TemporaryDirectory() as tmp:
                text = (FIXTURES / f"{name}.Dockerfile").read_text()
                if "crlf" in name:
                    text = text.replace("\r\n", "\n").replace("\n", "\r\n")
                repo_with(tmp, {"Dockerfile": text, ".dockerignore": ""})
                got = "flag" if "COPY-BEFORE-INSTALL" in run(tmp) else "ok"
                self.assertEqual(got, expected)


class OtherFindings(unittest.TestCase):
    def test_apt_split_per_build_arg_and_ci_without_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {
                "Dockerfile": "FROM node:24\nCOPY package.json package-lock.json ./\nRUN apt-get update\n"
                              "RUN apt-get install -y curl\nARG GIT_SHA\nRUN npm ci\nCOPY . .\n",
                ".dockerignore": "",
                ".github/workflows/ci.yml": "jobs:\n  b:\n    steps:\n      - uses: docker/build-push-action@v7\n",
            })
            out = run(tmp)
            self.assertIn("Dockerfile:3  APT-SPLIT", out)
            self.assertIn("Dockerfile:5  PER-BUILD-ARG", out)
            self.assertIn(".github/workflows/ci.yml:4  CI-NO-CACHE", out)
            self.assertNotIn("COPY-BEFORE-INSTALL", out)
            self.assertNotIn("NO-DOCKERIGNORE", out)

    def test_no_dockerignore_and_per_dockerfile_ignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"a/Dockerfile": "FROM alpine:3.21\n", "b/Dockerfile.api": "FROM alpine:3.21\n",
                            "b/Dockerfile.api.dockerignore": ".git\n"})
            out = run(tmp)
            self.assertIn("a/Dockerfile:1  NO-DOCKERIGNORE", out)
            self.assertNotIn("b/Dockerfile.api:1  NO-DOCKERIGNORE", out)
            self.assertIn("# 2 Dockerfile(s) checked", out)  # the .dockerignore file is not a Dockerfile

    def test_quiet_on_a_cache_friendly_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {
                "dockerfile": "ARG BUILD_DATE\nFROM node:24\nARG NODE_ENV=production\n"
                              "COPY package.json package-lock.json ./\n"
                              "RUN --mount=type=cache,target=/root/.npm npm ci\n"
                              "COPY <<EOF /etc/x.conf\nhello\nEOF\nCOPY . .\nARG GIT_SHA\nLABEL rev=$GIT_SHA\n",
                ".dockerignore": "",
                ".github/workflows/ci.yml": "jobs:\n  b:\n    steps:\n      - uses: docker/build-push-action@v7\n"
                                            "        with:\n          cache-from: type=gha,scope=app\n",
            })
            out = run(tmp)
            self.assertIn("0 finding(s)", out)

    def test_stage_built_from_a_dirty_stage_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Containerfile": "FROM node:24 AS deps\nCOPY . .\nFROM deps AS install\nRUN npm ci\n",
                            ".dockerignore": ""})
            self.assertIn("Containerfile:2  COPY-BEFORE-INSTALL", run(tmp))

    def test_suffixed_containerfile_is_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Containerfile.dev": "FROM python:3.13\nCOPY . .\nRUN pip install -r requirements.txt\n",
                            ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("# 1 Dockerfile(s) checked", out)
            self.assertIn("Containerfile.dev:2  COPY-BEFORE-INSTALL", out)

    def test_skips_dependency_folders_and_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"node_modules/x/Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n",
                            "docs/Dockerfile-tips.md": "COPY . .\nRUN npm ci\n"})
            self.assertIn("# 0 Dockerfile(s) checked", run(tmp))

    def test_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n"})
            before = sorted(p.relative_to(tmp) for p in Path(tmp).rglob("*"))
            run(tmp)
            self.assertEqual(before, sorted(p.relative_to(tmp) for p in Path(tmp).rglob("*")))


class HostileInput(unittest.TestCase):
    """The probe must never crash, hang, read outside the repo or echo terminal escapes."""

    def run_bounded(self, repo):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, str(SCRIPT), str(repo)], capture_output=True, text=True,
                                preexec_fn=limit_memory if resource else None,
                                env=env, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_symlinks_out_of_the_repo_are_not_read(self):
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as tmp:
            secret = Path(outside) / "secret.txt"
            secret.write_text("FROM a\nCOPY TOPSECRET-TOKEN .\nRUN npm ci\n")
            os.symlink(secret, Path(tmp) / "Dockerfile")
            os.symlink("/dev/zero", Path(tmp) / "Containerfile")
            os.symlink(Path(tmp) / "missing", Path(tmp) / "api.dockerfile")
            out = self.run_bounded(tmp)
            self.assertNotIn("TOPSECRET", out)
            self.assertIn("# 0 Dockerfile(s) checked", out)

    def test_workflows_folder_out_of_repo_or_unreadable(self):
        build = "jobs:\n  b:\n    steps:\n      - run: docker build -t TOPSECRET .\n"
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as tmp:
            (Path(outside) / "leak.yml").write_text(build)
            (Path(tmp) / ".github").mkdir()
            os.symlink(outside, Path(tmp) / ".github/workflows")
            out = self.run_bounded(tmp)
            self.assertNotIn("leak.yml", out)
            self.assertNotIn("TOPSECRET", out)
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as tmp:
            (Path(outside) / "leak.yml").write_text(build)
            (Path(tmp) / ".github/workflows").mkdir(parents=True)
            os.symlink(Path(outside) / "leak.yml", Path(tmp) / ".github/workflows/leak.yml")
            self.assertNotIn("leak.yml", self.run_bounded(tmp))  # a workflow file linked out of the repo
            if not (hasattr(os, "geteuid") and os.geteuid() == 0):
                os.unlink(Path(tmp) / ".github/workflows/leak.yml")
                os.rmdir(Path(tmp) / ".github/workflows")
                os.chmod(outside, 0)
                os.symlink(outside, Path(tmp) / ".github/workflows")
                try:
                    out = self.run_bounded(tmp)
                finally:
                    os.chmod(outside, 0o755)
                self.assertNotIn("UNREADABLE", out)  # an outside folder is not even listed
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            return  # root reads mode-000 folders and files
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {".github/workflows/a.yml": build, "Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n"})
            os.chmod(Path(tmp) / ".github/workflows/a.yml", 0)
            try:
                out = self.run_bounded(tmp)
            finally:
                os.chmod(Path(tmp) / ".github/workflows/a.yml", 0o644)
            self.assertIn(".github/workflows/a.yml:1  UNREADABLE", out)
            self.assertIn("Dockerfile:2  COPY-BEFORE-INSTALL", out)
            os.chmod(Path(tmp) / ".github/workflows", 0)
            try:
                out = self.run_bounded(tmp)
            finally:
                os.chmod(Path(tmp) / ".github/workflows", 0o755)
            self.assertIn(".github/workflows:1  UNREADABLE", out)
            self.assertIn("Dockerfile:2  COPY-BEFORE-INSTALL", out)

    def test_fifo_and_directories_do_not_hang_or_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkfifo(Path(tmp) / "Dockerfile")
            (Path(tmp) / ".github/workflows").mkdir(parents=True)
            os.mkfifo(Path(tmp) / ".github/workflows/ci.yml")
            (Path(tmp) / ".github/workflows/x.yml").mkdir()
            (Path(tmp) / "Dockerfile.dev").mkdir()
            self.assertIn("# 0 Dockerfile(s) checked", self.run_bounded(tmp))

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads mode-000 files")
    def test_unreadable_file_is_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"a/Dockerfile": "FROM a\n", "b/Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n",
                            "b/.dockerignore": ""})
            os.chmod(Path(tmp) / "a/Dockerfile", 0)
            try:
                out = self.run_bounded(tmp)
            finally:
                os.chmod(Path(tmp) / "a/Dockerfile", 0o644)
            self.assertIn("a/Dockerfile:1  UNREADABLE", out)
            self.assertIn("b/Dockerfile:2  COPY-BEFORE-INSTALL", out)  # one bad file loses no other finding

    def test_malformed_json_copy_and_oversized_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"a/Dockerfile": 'FROM a\nCOPY [1, "."]\nCOPY [null]\nCOPY [[".", "."]]\nRUN npm ci\n',
                            "b/Dockerfile": "FROM a\n" + "#" * (1024 * 1024) + "\n"})
            out = self.run_bounded(tmp)
            self.assertIn("b/Dockerfile:1  UNREADABLE", out)
            self.assertIn("# 2 Dockerfile(s) checked", out)

    def test_control_characters_are_not_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\nCOPY \x1b]8;;http://x\x07evil\u202e .\nRUN npm ci\n", ".dockerignore": ""})
            out = self.run_bounded(tmp)
            self.assertIn("COPY-BEFORE-INSTALL", out)
            self.assertFalse(any(ord(c) < 32 and c != "\n" or c == "\u202e" for c in out))


class Precision(unittest.TestCase):
    def test_glob_manifest_copy_is_not_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"a/Dockerfile": "FROM node:24\nCOPY package*.json requirements*.txt [Gg]emfile* ./\n"
                                            "RUN npm ci\nCOPY . .\n",
                            "b/Dockerfile": "FROM node:24\nCOPY *.* ./\nRUN npm ci\n",
                            "c/Dockerfile": "FROM node:24\nCOPY * ./\nRUN npm ci\n"})
            out = run(tmp)
            self.assertNotIn("a/Dockerfile:2  COPY-BEFORE-INSTALL", out)
            self.assertIn("b/Dockerfile:2  COPY-BEFORE-INSTALL", out)
            self.assertIn("c/Dockerfile:2  COPY-BEFORE-INSTALL", out)

    def test_two_phase_install_needs_the_same_tool_before_the_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {
                "a/Dockerfile": "FROM python:3.13\nCOPY requirements.txt ./\nRUN python3 -m pip install -r requirements.txt\n"
                                "COPY . .\nRUN pip3 install .\n",
                "b/Dockerfile": "FROM node:24\nRUN npm install -g npm@10\nCOPY . .\nRUN npm ci\n",
                "c/Dockerfile": "FROM python:3.13\nRUN pip install --upgrade pip\nCOPY . .\nRUN pip install -r requirements.txt\n",
                "d/Dockerfile": "FROM rust:1.83\nRUN cargo install cargo-chef\nCOPY . .\nRUN cargo build --release\n",
                "e/Dockerfile": "FROM python:3.13 AS deps\nCOPY uv.lock pyproject.toml ./\nRUN uv sync --no-install-project\n"
                                "FROM deps\nCOPY . .\nRUN uv sync\n",
            })
            out = run(tmp)
            self.assertNotIn("a/Dockerfile:4  COPY-BEFORE-INSTALL", out)
            self.assertIn("b/Dockerfile:3  COPY-BEFORE-INSTALL", out)  # a global tool is not the project's deps
            self.assertIn("c/Dockerfile:3  COPY-BEFORE-INSTALL", out)
            self.assertIn("d/Dockerfile:3  COPY-BEFORE-INSTALL", out)
            self.assertNotIn("e/Dockerfile:5  COPY-BEFORE-INSTALL", out)  # inherited from the deps stage

    def test_apt_options_before_the_subcommand(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {
                "a/Dockerfile": "FROM debian:12\nRUN apt-get update && apt-get -y install curl\n",
                "b/Dockerfile": "FROM debian:12\nRUN apt-get -qq update\nRUN apt-get -qq -y install curl\n",
                "c/Dockerfile": "FROM debian:12\nCOPY . .\nRUN apt-get -y --no-install-recommends install curl\n",
            })
            out = run(tmp)
            self.assertNotIn("a/Dockerfile:2  APT-SPLIT", out)
            self.assertIn("b/Dockerfile:2  APT-SPLIT", out)
            self.assertNotIn("b/Dockerfile:3  APT-SPLIT", out)
            self.assertIn("c/Dockerfile:2  COPY-BEFORE-INSTALL", out)

    def test_heredoc_after_shell_arithmetic_is_still_joined(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24\nRUN echo $((1<<4)) && cat <<EOF > /f\nhello\nEOF\n"
                                          "COPY . .\nRUN npm ci\n", ".dockerignore": ""})
            self.assertIn("Dockerfile:5  COPY-BEFORE-INSTALL", run(tmp))

    def test_ci_cache_is_judged_per_build_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {
                ".github/workflows/ci.yml": "jobs:\n  cached:\n    runs-on: ubuntu-latest\n    steps:\n"
                                            "      - uses: docker/build-push-action@v7\n        with:\n"
                                            "          cache-from: type=gha,scope=app\n"
                                            "  plain:\n    runs-on: ubuntu-latest\n    steps:\n"
                                            "    - uses: actions/checkout@v5\n    - run: docker build -t app .\n",
            })
            out = run(tmp)
            self.assertIn(".github/workflows/ci.yml:12  CI-NO-CACHE", out)
            self.assertEqual(out.count("CI-NO-CACHE"), 1)

    def test_names_the_language_install_not_apt(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24\nCOPY . .\nRUN apt-get update && apt-get install -y curl\n"
                                          "RUN npm ci\n", ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("before `npm ci` at line 4", out)
            with tempfile.TemporaryDirectory() as tmp2:
                repo_with(tmp2, {"Dockerfile": "FROM debian\nCOPY . .\nRUN apt-get install -y curl\n",
                                 ".dockerignore": ""})
                self.assertIn("before `apt-get install` at line 3", run(tmp2))

    def test_apt_and_npm_in_one_run_names_npm(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24\nCOPY . .\nARG GIT_SHA\n"
                                          "RUN apt-get update && apt-get install -y git && npm ci\n", ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("Dockerfile:2  COPY-BEFORE-INSTALL  copies `.` before `npm ci` at line 4", out)
            self.assertIn("Dockerfile:3  PER-BUILD-ARG  `GIT_SHA` is declared before `npm ci` at line 4", out)

    def test_per_build_arg_names_the_later_language_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24\nARG BUILD_DATE\nRUN apt-get install -y curl\nRUN npm ci\n",
                            ".dockerignore": ""})
            out = run(tmp)
            self.assertEqual(out.count("PER-BUILD-ARG"), 1, out)
            self.assertIn("`BUILD_DATE` is declared before `npm ci` at line 4", out)

    def test_every_per_build_arg_before_an_install_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24\nARG BUILD_DATE\nRUN apt-get install -y curl\nARG GIT_SHA\nRUN npm ci\n",
                            ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("`BUILD_DATE` is declared before", out)
            self.assertIn("Dockerfile:4  PER-BUILD-ARG  `GIT_SHA` is declared before `npm ci` at line 5", out)

    def test_many_per_build_args_and_installs_stay_linear(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = "FROM a\n" + "ARG SHA\n" * 60000 + "RUN apk add a\n" * 40000 + "RUN npm ci\n"
            repo_with(tmp, {"Dockerfile": body, ".dockerignore": ""})
            out = run(tmp)  # 20 s timeout: a quadratic pending loop takes minutes here
            self.assertEqual(out.count("PER-BUILD-ARG"), 60000)
            self.assertIn("`SHA` is declared before `npm ci` at line 100002", out)

    def test_one_huge_copy_or_env_token_stays_linear(self):
        big = "a" * (1024 * 1024 - 64)
        for line, kind in ((f"COPY {big} .", "COPY-BEFORE-INSTALL"), (f"ENV GIT_SHA={big}", "PER-BUILD-ARG")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                repo_with(tmp, {"Dockerfile": f"FROM a\n{line}\nRUN npm ci\n", ".dockerignore": ""})
                self.assertIn(kind, run(tmp))  # 20 s timeout: shlex on one 1 MiB token takes about a minute

    def test_long_run_line_does_not_backtrack(self):
        for word in ("mvn x ", "gradle x "):
            with self.subTest(word=word), tempfile.TemporaryDirectory() as tmp:
                repo_with(tmp, {"Dockerfile": "FROM a\nRUN " + word * (900 * 1024 // len(word)) + "\n",
                                ".dockerignore": ""})
                self.assertIn("0 finding(s)", run(tmp))  # 20 s timeout: an unbounded `.*` takes minutes here

    def test_per_build_arg_is_scoped_to_its_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a AS x\nARG GIT_SHA\nFROM b\nRUN npm ci\n", ".dockerignore": ""})
            self.assertNotIn("PER-BUILD-ARG", run(tmp))

    def test_reported_system_install_arg_does_not_cross_into_the_next_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a AS x\nARG GIT_SHA\nRUN apk add git\nFROM b\nRUN npm ci\n",
                            ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("`GIT_SHA` is declared before `apk add` at line 3", out)
            self.assertNotIn("`npm ci`", out)

    def test_a_closed_pipe_ends_quietly(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\n" + "ARG GIT_SHA\n" * 20000 + "RUN npm ci\n", ".dockerignore": ""})
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            proc = subprocess.Popen([sys.executable, str(SCRIPT), tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    env=env, preexec_fn=limit_memory if resource else None)
            proc.stdout.readline()
            proc.stdout.close()  # like `| head -1`
            err = proc.stderr.read()
            proc.stderr.close()
            proc.wait(timeout=20)
            self.assertNotIn(b"BrokenPipeError", err)
            self.assertNotIn(b"Traceback", err)

    def test_escape_sequences_leave_no_remnant(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\nENV GIT_\x1b[31mX=1\nCOPY \x1b]8;;http://x\x07src\x1b]8;;\x07 .\nRUN npm ci\n",
                            ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("`GIT_X`", out)
            self.assertIn("copies `src`", out)
            self.assertNotIn("[31m", out)
            self.assertNotIn("8;;", out)

    def test_legacy_env_form_with_equals_in_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\nENV GIT_SHA a=b\nENV PATH /x\nRUN npm ci\n", ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("Dockerfile:2  PER-BUILD-ARG  `GIT_SHA`", out)
            self.assertEqual(out.count("PER-BUILD-ARG"), 1, out)

    def test_quoted_env_value_is_not_a_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": 'FROM a\nENV OPTS="--x GIT_secretvalue=1"\nRUN npm ci\n', ".dockerignore": ""})
            out = run(tmp)
            self.assertNotIn("GIT_secretvalue", out)
            self.assertNotIn("PER-BUILD-ARG", out)

    def test_long_and_nbsp_paths_are_printed_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            deep = "d" * 70 + "/" + "e" * 70
            repo_with(tmp, {deep + "/Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n", deep + "/.dockerignore": "",
                            "my\u00a0app/Dockerfile": "FROM a\nCOPY . .\nRUN npm ci\n", "my\u00a0app/.dockerignore": ""})
            out = run(tmp)
            self.assertIn(deep + "/Dockerfile:2  COPY-BEFORE-INSTALL", out)
            self.assertIn("my\u00a0app/Dockerfile:2  COPY-BEFORE-INSTALL", out)

    def test_one_finding_per_copy_across_inheriting_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM node:24 AS base\nCOPY . .\nRUN apt-get install -y curl\n"
                                          "FROM base\nRUN npm ci\n", ".dockerignore": ""})
            out = run(tmp)
            self.assertEqual(out.count("COPY-BEFORE-INSTALL"), 1, out)
            self.assertIn("Dockerfile:2  COPY-BEFORE-INSTALL  copies `.` before `npm ci` at line 5", out)

    def test_per_build_arg_matches_whole_names_and_prints_no_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"Dockerfile": "FROM a\nENV XDG_DATA_DIRS=/usr/share SHARP_IGNORE=1\nARG TINI_SHA256=abc\n"
                                          "ENV GIT_TOKEN=hunter2\nRUN npm ci\n", ".dockerignore": ""})
            out = run(tmp)
            self.assertIn("Dockerfile:4  PER-BUILD-ARG  `GIT_TOKEN`", out)
            self.assertNotIn("hunter2", out)
            self.assertNotIn("XDG_DATA_DIRS", out)
            self.assertNotIn("TINI_SHA256", out)

    def test_here_string_and_late_escape_directive(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"a/Dockerfile": "FROM a\nRUN cat <<< hi\nCOPY . .\nRUN npm ci\n", "a/.dockerignore": "",
                            "b/Dockerfile": "# syntax=docker/dockerfile:1\n# escape=`\nFROM a\nCOPY . .\nRUN npm `\n  ci\n",
                            "b/.dockerignore": ""})
            out = run(tmp)
            self.assertIn("a/Dockerfile:3  COPY-BEFORE-INSTALL", out)
            self.assertIn("b/Dockerfile:4  COPY-BEFORE-INSTALL", out)

    def test_markdown_named_like_a_dockerfile_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_with(tmp, {"docs/Dockerfile.md": "COPY . .\nRUN npm ci\n"})
            self.assertIn("# 0 Dockerfile(s) checked", run(tmp))


if __name__ == "__main__":
    unittest.main()
