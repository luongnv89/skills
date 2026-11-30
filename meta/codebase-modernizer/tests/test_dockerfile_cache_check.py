"""Tests for extras/codebase-modernizer/scripts/dockerfile_cache_check.py.

Run: python3 -m unittest discover -s meta/codebase-modernizer/tests -p 'test_*.py' -v
Fixtures: one Dockerfile per case, expected COPY-BEFORE-INSTALL verdict in
fixtures/expected.tsv (flag / ok). The CRLF case is converted at run time so a
git line-ending setting cannot hide it.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPT = ROOT / "extras/codebase-modernizer/scripts/dockerfile_cache_check.py"
FIXTURES = HERE / "fixtures"


def run(repo):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, str(SCRIPT), str(repo)], capture_output=True, text=True, env=env)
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
        self.assertGreaterEqual(len(cases), 26)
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


if __name__ == "__main__":
    unittest.main()
