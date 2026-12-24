"""Tests for automation-ready's transcript summariser.

Run: python3 -m unittest discover -s meta/automation-ready/tests -p 'test_*.py' -v
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "skills" / "automation-ready" / "scripts" / "agent_history.py"
spec = importlib.util.spec_from_file_location("agent_history", SCRIPT)
agent_history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent_history)


class CommandKeyTests(unittest.TestCase):
    def test_names_program_and_subcommand_only(self) -> None:
        cases = {
            "cd /srv/app && npm run build": "npm run build",
            "npm test -- --watch=false": "npm test",
            "git push origin feat/secret-name": "git push",
            "python3 -m unittest discover -s tests": "python -m unittest",
            "python3 tools/build.py --token abc": "python build.py",
            "sudo env FOO=bar docker build .": "docker build",
            "for f in *.py; do ruff check $f; done": "ruff",
            "if ! make lint; then echo no; fi": "make lint",
            "echo hi": "echo",
            "": "shell",
        }
        for command, key in cases.items():
            with self.subTest(command=command):
                self.assertEqual(agent_history.command_key(command), key)

    def test_never_returns_a_secret(self) -> None:
        for command in ("API_KEY=sk-live-123 curl -H 'x: sk-live-123' https://e.test",
                        "gh auth login --with-token sk-live-123=",
                        "cat 'unterminated sk-live-123"):
            with self.subTest(command=command):
                self.assertNotIn("sk-live", agent_history.command_key(command))


class ClassifyTests(unittest.TestCase):
    def test_classes(self) -> None:
        cases = {
            "The user doesn't want to proceed with this tool use.": "declined",
            "[Tool call skipped: the turn paused before this call ran.]": "declined",
            "FATAL ERROR: JavaScript heap out of memory": "out-of-memory",
            "Exit code 137\nKilled": "out-of-memory",
            "write failed: No space left on device": "disk-full",
            "fork: Resource temporarily unavailable": "cpu-or-process-limit",
            "Command timed out after 2m 0s": "timeout",
            "String to replace not found in file.": "edit-mismatch",
            "zsh: command not found: pnpm": "not-found",
            "Exit code 1\n2 failed": "exit-nonzero",
            "boom": "other",
        }
        for text, kind in cases.items():
            with self.subTest(text=text):
                self.assertEqual(agent_history.classify(text), kind)


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.repo = root / "app"
        self.repo.mkdir()
        self.config = root / "config"
        self.now = datetime.now(timezone.utc) - timedelta(hours=2)
        self.count = 0

    def folder(self, path: Path | None = None) -> Path:
        name = re.sub(r"[^A-Za-z0-9]", "-", str(path or self.repo))
        folder = self.config / "projects" / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def call(self, tool: str, data: dict, took: float, *, at: float = 0, error: str | None = None,
             cwd: str | None = None, start: datetime | None = None) -> list[str]:
        self.count += 1
        ident = f"toolu_{self.count}"
        begin = (start or self.now) + timedelta(seconds=at)
        stamp = lambda t: t.isoformat().replace("+00:00", "Z")  # noqa: E731
        common = {"cwd": cwd or str(self.repo)}
        return [
            json.dumps({"type": "assistant", "timestamp": stamp(begin), **common, "message": {
                "content": [{"type": "tool_use", "id": ident, "name": tool, "input": data}]}}),
            json.dumps({"type": "user", "timestamp": stamp(begin + timedelta(seconds=took)), **common, "message": {
                "content": [{"type": "tool_result", "tool_use_id": ident, "is_error": error is not None,
                             "content": error or "ok"}]}}),
        ]

    def write(self, name: str, *calls: list[str], folder: Path | None = None) -> Path:
        path = (folder or self.folder()) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(line for call in calls for line in call) + "\n", encoding="utf-8")
        return path

    def run_main(self, *extra: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = agent_history.main(["--repo", str(self.repo), "--config-dir", str(self.config), *extra])
        return code, out.getvalue(), err.getvalue()

    def report(self, *extra: str) -> dict:
        code, out, err = self.run_main("--json", *extra)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_ranks_by_total_time_and_points_at_the_slowest_call(self) -> None:
        path = self.write("s1.jsonl", self.call("Bash", {"command": "npm test"}, 90),
                          self.call("Bash", {"command": "npm test -- a"}, 30, at=100),
                          self.call("Read", {"file_path": "x"}, 1, at=200))
        rows = self.report()["slow"]
        self.assertEqual([r["key"] for r in rows], ["Bash: npm test", "Read"])
        self.assertEqual((rows[0]["calls"], rows[0]["total_s"], rows[0]["max_s"]), (2, 120.0, 90.0))
        self.assertEqual(rows[0]["slowest"], f"{path}:1")

    def test_leaves_out_user_waits_delegation_background_and_long_gaps(self) -> None:
        self.write("s1.jsonl", self.call("AskUserQuestion", {}, 500), self.call("Agent", {}, 400),
                   self.call("Bash", {"command": "npm start", "run_in_background": True}, 300),
                   self.call("Bash", {"command": "sed -n 1p a"}, 14000),
                   self.call("Bash", {"command": "make"}, 5, error="The user doesn't want to proceed"),
                   self.call("Bash", {"command": "make"}, 5))
        report = self.report()
        self.assertEqual([(r["key"], r["calls"]) for r in report["slow"]], [("Bash: make", 1)])
        self.assertEqual((report["waits_left_out"], report["declined"]), (1, 1))

    def test_copied_records_of_a_resumed_session_count_once(self) -> None:
        call = self.call("Bash", {"command": "make"}, 5)
        self.write("s1.jsonl", call)
        self.write("s2.jsonl", call)
        self.assertEqual(self.report()["calls"], 1)

    def test_failures_rank_by_sessions_and_compute_limits_are_separate(self) -> None:
        self.write("s1.jsonl", self.call("Bash", {"command": "npm test"}, 5, error="heap out of memory"),
                   self.call("Edit", {}, 1, error="String to replace not found"))
        self.write("s2.jsonl", self.call("Bash", {"command": "npm test"}, 5, error="Exit code 137"))
        report = self.report()
        self.assertEqual((report["failures"][0]["class"], report["failures"][0]["sessions"]), ("out-of-memory", 2))
        self.assertEqual([r["class"] for r in report["compute"]["limits_hit"]], ["out-of-memory"])

    def test_parallel_and_repeated_commands(self) -> None:
        self.write("s1.jsonl", *[self.call("Bash", {"command": "cargo build"}, 60, at=i * 10) for i in range(3)])
        report = self.report()
        self.assertEqual(report["compute"]["peak_parallel_bash_30s"], 3)
        self.assertEqual(report["repeats"], [{"key": "Bash: cargo build", "extra_runs": 2, "extra_s": 120.0}])

    def test_reads_subagents_and_skips_other_repositories(self) -> None:
        self.write("s1/subagents/agent-a.jsonl", self.call("Bash", {"command": "make"}, 5))
        other = Path(f"{self.repo}-other")
        self.write("s9.jsonl", self.call("Bash", {"command": "make"}, 5, cwd=str(other)), folder=self.folder(other))
        report = self.report()
        self.assertEqual((report["calls"], report["sessions"]), (1, 1))

    def test_linked_worktrees_belong_to_the_repository(self) -> None:
        tree = self.repo.parent / "app-wt"
        git = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        # A git hook exports GIT_DIR: without this, the commit would land in the real repository.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for args in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "x"],
                     ["worktree", "add", "-q", "--detach", str(tree)]):
            subprocess.run([*git, *args], check=True, capture_output=True, env=env)
        expected = {str(self.repo), str(tree)}
        for start in (self.repo, tree):
            with self.subTest(start=start.name):
                self.assertEqual(set(agent_history.repo_roots(start)), expected)
        self.write("s1.jsonl", self.call("Bash", {"command": "make"}, 5, cwd=str(tree)), folder=self.folder(tree))
        self.assertEqual(self.report()["calls"], 1)

    def test_old_calls_and_broken_lines(self) -> None:
        old = self.now - timedelta(days=90)
        path = self.write("s1.jsonl", self.call("Bash", {"command": "make"}, 5, start=old),
                          self.call("Bash", {"command": "make"}, 5))
        with path.open("a", encoding="utf-8") as handle:
            handle.write('{"type":"user","message": "tool_use" broken\n')
            handle.write('{"tool_use_id": 1, "truncated\n')
        report = self.report("--days", "30")
        self.assertEqual((report["calls"], report["unread_lines"]), (1, 2))

    def test_output_never_holds_a_command_or_an_error_message(self) -> None:
        self.write("s1.jsonl", self.call("Bash", {"command": "curl -H 'Auth: sk-live-123' https://e.test"}, 5,
                                         error="Exit code 7 token sk-live-123"))
        for flags in ((), ("--json",)):
            code, out, _ = self.run_main(*flags)
            self.assertEqual(code, 0)
            self.assertNotIn("sk-live", out)

    def test_no_history_exits_3(self) -> None:
        code, out, err = self.run_main()
        self.assertEqual((code, out), (3, ""))
        self.assertTrue(err.startswith("Error:"))


if __name__ == "__main__":
    unittest.main()
