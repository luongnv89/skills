"""Tests for skills/agent-text-audit/scripts/agent_text_audit.py.

Run: python3 -m unittest discover -s meta/agent-text-audit/tests -p 'test_*.py' -v
Each test builds a throwaway git repository and work directory, and writes the run
transcripts itself, so no agent CLI, model or network is used.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPT = ROOT / "skills/agent-text-audit/scripts/agent_text_audit.py"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **GIT_ENV)
ENV.pop("CLAUDE_CONFIG_DIR", None)
FILES = {
    "AGENTS.md": "# Agents\n- Run the tests with python3 -m unittest.\n- Use snake_case.\n- Read docs/arch.md first.\n",
    "CLAUDE.md": "@AGENTS.md\n",
    "docs/arch.md": "# Architecture\nOne module, app.py, with one function per command.\n"
    * 3,
    "docs/style.md": "# Style\nPrefer short functions. Write docstrings.\n" * 4,
    ".claude/skills/demo/SKILL.md": '---\nname: demo\ndescription: "Demo."\n---\n# Demo\nDo the demo.\n',
    "app.py": "def add(a, b):\n    return a + b\n",
    "README.md": "# Fixture\n",
}
TEXT = [
    "AGENTS.md",
    "CLAUDE.md",
    "docs/arch.md",
    "docs/style.md",
    ".claude/skills/demo/SKILL.md",
]


def run(*args, cwd=None, env=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=dict(ENV, **(env or {})),
        cwd=cwd,
    )


def git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
        text=True,
        env=ENV,
    ).stdout


class Fixture(unittest.TestCase):
    REPO_NAME = "repo"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.repo, self.work = base / self.REPO_NAME, base / "work"
        self.repo.mkdir()
        self.work.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        for rel, text in FILES.items():
            self.write(self.repo / rel, text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "init")
        self.write(self.work / "tasks/t1.md", "Add a sub(a, b) function to app.py.\n")
        self.write(self.work / "minimal/AGENTS.md", "# Agents\n- Run the tests.\n")
        self.prereg = {
            "agent_model": "sonnet",
            "judge_model": "opus",
            "replicates": 3,
            "margin": 2,
            "probe_points": 4,
            "judge_points": 6,
            "text": list(TEXT),
            "conditions": {
                "A": {"remove": [], "replace": {}},
                "B": {"remove": ["docs/style.md"], "replace": {}},
                "C": {
                    "remove": [
                        "docs/style.md",
                        "docs/arch.md",
                        ".claude/skills/demo/SKILL.md",
                    ],
                    "replace": {"AGENTS.md": "minimal/AGENTS.md"},
                },
            },
            "tasks": [
                {
                    "id": "t1",
                    "prompt_file": "tasks/t1.md",
                    "rubric": [
                        {"criterion": "sub exists", "points": 4},
                        {"criterion": "small diff", "points": 2},
                    ],
                    "probes": [
                        {"id": "has-sub", "cmd": "grep -q 'def sub' app.py"},
                        {
                            "id": "compiles",
                            "cmd": sys.executable + " -m py_compile app.py",
                        },
                    ],
                    "artifacts": ["out/*.txt"],
                }
            ],
        }

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def save_prereg(self):
        self.write(self.work / "prereg.json", json.dumps(self.prereg))

    def build(self):
        self.save_prereg()
        proc = run("conditions", str(self.repo), "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.key = json.loads((self.work / "key.json").read_text())
        self.manifest = json.loads((self.work / "manifest.json").read_text())
        return proc

    def ids(self, condition):
        return sorted(i for i, row in self.key.items() if row["condition"] == condition)

    def transcript(self, run_id, calls=(), finish=True, error=False, plugins=()):
        repo = self.work / "runs" / run_id / "repo"
        lines = [
            {
                "type": "system",
                "subtype": "init",
                "cwd": str(repo),
                "skills": ["demo"],
                "plugins": list(plugins),
                "mcp_servers": [],
            }
        ]
        for number, call in enumerate(
            calls
        ):  # (name, input) or (name, input, "failed")
            lines.append(
                {
                    "type": "assistant",
                    "message": {
                        "content": [
                            {"type": "text", "text": "working"},
                            {
                                "type": "tool_use",
                                "id": "tu_%d" % number,
                                "name": call[0],
                                "input": call[1],
                            },
                        ]
                    },
                }
            )
            lines.append(
                {
                    "type": "user",
                    "message": {
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": "tu_%d" % number,
                                "is_error": len(call) > 2,
                                "content": "out",
                            }
                        ]
                    },
                }
            )
        if finish:
            lines.append(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": error,
                    "result": "done",
                }
            )
        (self.work / "runs" / run_id / "transcript.jsonl").write_text(
            "\n".join(json.dumps(record) for record in lines) + "\n"
        )

    def finish_all(self, solved=("A", "B", "C"), extra=None):
        """Give every run a clean transcript; runs of the solved conditions also implement the task."""
        for run_id, row in self.key.items():
            repo = self.work / "runs" / run_id / "repo"
            calls = [("Read", {"file_path": str(repo / "app.py")})] + list(
                (extra or {}).get(run_id, [])
            )
            if row["condition"] in solved:
                with open(repo / "app.py", "a") as handle:
                    handle.write("\n\ndef sub(a, b):\n    return a - b\n")
            self.transcript(run_id, calls)

    def judge(self, scores):
        for run_id, row in self.key.items():
            target = self.work / "blind" / row["task"] / run_id
            if target.is_dir():
                self.write(
                    target / "score.json",
                    json.dumps({"scores": scores[row["condition"]], "notes": ""}),
                )

    def grade(self, scores, solved=("A", "B", "C")):
        self.build()
        self.finish_all(solved)
        for step in ("opens", "probe", "blind"):
            proc = run(step, "--work", str(self.work))
            self.assertEqual(proc.returncode, 0, step + ": " + proc.stderr)
        self.judge(scores)
        return run("score", "--work", str(self.work))


class InventoryTest(Fixture):
    def test_classes_and_load_modes(self):
        proc = run("inventory", str(self.repo), "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = {r["path"]: r for r in json.loads(proc.stdout)["files"]}
        self.assertEqual(sorted(rows), sorted(TEXT))
        self.assertEqual(
            (rows["AGENTS.md"]["class"], rows["AGENTS.md"]["load"]), ("root", "auto")
        )
        self.assertEqual(
            (rows["docs/arch.md"]["class"], rows["docs/arch.md"]["load"]),
            ("doc", "on-demand"),
        )
        self.assertEqual(rows[".claude/skills/demo/SKILL.md"]["class"], "skill")
        self.assertEqual(rows["docs/arch.md"]["bytes"], len(FILES["docs/arch.md"]))
        self.assertNotIn("README.md", rows)
        self.assertNotIn("app.py", rows)

    def test_import_makes_a_doc_auto_and_globs_adjust_the_set(self):
        self.write(self.repo / "CLAUDE.md", "@AGENTS.md\n@docs/arch.md\n")
        proc = run(
            "inventory",
            str(self.repo),
            "--json",
            "--include",
            "README.md",
            "--exclude",
            "docs/style.md",
        )
        rows = {r["path"]: r for r in json.loads(proc.stdout)["files"]}
        self.assertEqual(rows["docs/arch.md"]["load"], "auto")
        self.assertIn("README.md", rows)
        self.assertNotIn("docs/style.md", rows)

    def test_nested_root_files_and_named_docs(self):
        self.write(self.repo / "pkg/AGENTS.md", "# Nested\n")
        self.write(self.repo / "docs/conventions.md", "# Conventions\n")
        self.write(self.repo / "CONVENTIONS.md", "# Conventions\n")
        self.write(self.repo / ".cursor/rules/style.mdc", "- rule\n")
        rows = {
            r["path"]: r
            for r in json.loads(run("inventory", str(self.repo), "--json").stdout)[
                "files"
            ]
        }
        self.assertEqual(
            (rows["pkg/AGENTS.md"]["class"], rows["pkg/AGENTS.md"]["load"]),
            ("root", "auto"),
        )
        self.assertEqual(
            (rows["docs/conventions.md"]["class"], rows["docs/conventions.md"]["load"]),
            ("doc", "on-demand"),
        )
        self.assertEqual(rows["CONVENTIONS.md"]["class"], "doc")
        self.assertEqual(
            (
                rows[".cursor/rules/style.mdc"]["class"],
                rows[".cursor/rules/style.mdc"]["load"],
            ),
            ("rule", "auto"),
        )

    def test_table_output_and_write_nothing(self):
        before = git(self.repo, "status", "--porcelain")
        proc = run("inventory", str(self.repo))
        self.assertTrue(proc.stdout.startswith("class\tload\tbytes\tlines\tpath\n"))
        self.assertIn("# total: 5 files", proc.stdout)
        self.assertEqual(git(self.repo, "status", "--porcelain"), before)

    def test_outside_a_repository_is_an_error(self):
        with tempfile.TemporaryDirectory() as empty:
            proc = run("inventory", empty)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Error:", proc.stderr)
        self.assertIn("not inside a git repository", proc.stderr)

    def test_no_subcommand_is_an_error(self):
        proc = run()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no subcommand given", proc.stderr)


class ConditionsTest(Fixture):
    def refused(self, fragment):
        self.save_prereg()
        proc = run("conditions", str(self.repo), "--work", str(self.work))
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn(fragment, proc.stderr)
        self.assertFalse(
            (self.work / "runs").exists(), "a refused prereg must build nothing"
        )

    def test_builds_blind_single_commit_runs(self):
        proc = self.build()
        self.assertIn("built 9 runs", proc.stdout)
        self.assertEqual(len(self.key), 9)
        for run_id, row in self.key.items():
            repo = self.work / "runs" / run_id / "repo"
            self.assertEqual(git(repo, "rev-list", "--count", "HEAD").strip(), "1")
            self.assertEqual(git(repo, "status", "--porcelain"), "")
            self.assertEqual(git(repo, "remote"), "")
            self.assertEqual((repo / "app.py").read_text(), FILES["app.py"])
            self.assertEqual((repo / "docs/style.md").exists(), row["condition"] == "A")
            self.assertEqual((repo / "docs/arch.md").exists(), row["condition"] != "C")
            expected = (
                "# Agents\n- Run the tests.\n"
                if row["condition"] == "C"
                else FILES["AGENTS.md"]
            )
            self.assertEqual((repo / "AGENTS.md").read_text(), expected)
        listing = (self.work / "runs.tsv").read_text()
        self.assertEqual(listing.splitlines()[0], "id\ttask\trepo\tprompt\ttranscript")
        for line in listing.splitlines()[1:]:
            self.assertNotRegex(
                line.split("\t")[0] + line.split("\t")[2].split("/runs/")[1],
                r"(^|[/_-])[ABC]([/_-]|\d|$)",
            )
        self.assertNotIn("condition", json.dumps(self.manifest["runs"]))
        self.assertEqual(self.manifest["auto"], ["AGENTS.md", "CLAUDE.md"])
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 1)

    def test_second_build_refuses_and_reset_rebuilds_one_run(self):
        self.build()
        again = run("conditions", str(self.repo), "--work", str(self.work))
        self.assertEqual(again.returncode, 2)
        self.assertIn("already holds built runs", again.stderr)
        run_id = self.ids("B")[0]
        repo = self.work / "runs" / run_id / "repo"
        self.write(repo / "junk.txt", "x")
        self.transcript(run_id)
        proc = run(
            "conditions", str(self.repo), "--work", str(self.work), "--reset", run_id
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((repo / "junk.txt").exists())
        self.assertFalse((repo.parent / "transcript.jsonl").exists())
        self.assertFalse((repo / "docs/style.md").exists())
        bad = run(
            "conditions",
            str(self.repo),
            "--work",
            str(self.work),
            "--reset",
            "r-zzzzzz",
        )
        self.assertIn("is not a run id", bad.stderr)

    def test_revert_rebuilds_the_state_before_a_commit(self):
        self.write(
            self.repo / "app.py",
            FILES["app.py"] + "\n\ndef sub(a, b):\n    return a - b\n",
        )
        git(self.repo, "commit", "-qam", "feat: sub")
        self.prereg["tasks"][0]["revert"] = git(self.repo, "rev-parse", "HEAD").strip()
        self.build()
        for run_id in self.key:
            self.assertEqual(
                (self.work / "runs" / run_id / "repo/app.py").read_text(),
                FILES["app.py"],
            )

    def test_same_judge_model_is_refused(self):
        self.prereg["judge_model"] = "sonnet"
        self.refused("'judge_model' must differ")

    def test_fewer_than_three_replicates_is_refused(self):
        self.prereg["replicates"] = 2
        self.refused("'replicates' must be an integer of at least 3")

    def test_condition_touching_code_is_refused(self):
        self.prereg["conditions"]["B"]["remove"].append("app.py")
        self.refused("differ in more than the text under test: app.py")

    def test_conditions_must_shrink(self):
        self.prereg["conditions"]["B"]["remove"] = []
        self.refused("text bytes must shrink A > B > C")

    def test_one_probe_or_a_rubric_mismatch_is_refused(self):
        self.prereg["tasks"][0]["probes"].pop()
        self.refused("at least 2 objects")
        self.prereg["tasks"][0]["probes"].append({"id": "x", "cmd": "true"})
        self.prereg["tasks"][0]["rubric"][0]["points"] = 1
        self.refused("rubric points sum to 3")

    def test_missing_margin_or_prereg_is_refused(self):
        del self.prereg["margin"]
        self.refused("'margin' must be a number above 0")
        (self.work / "prereg.json").unlink()
        proc = run("conditions", str(self.repo), "--work", str(self.work))
        self.assertIn("prereg.json not found", proc.stderr)

    def test_inventory_text_must_be_measured_or_excluded(self):
        self.prereg["text"].remove("docs/style.md")
        self.prereg["conditions"]["B"]["remove"] = [".claude/skills/demo/SKILL.md"]
        self.prereg["conditions"]["C"]["remove"] = [
            "docs/arch.md",
            ".claude/skills/demo/SKILL.md",
        ]
        self.refused("neither in 'text' nor matched by 'excluded'")
        self.prereg["excluded"] = ["docs/sty*"]
        self.build()

    def check_refused(self, fragment):
        self.save_prereg()
        proc = run("conditions", str(self.repo), "--work", str(self.work), "--check")
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn(fragment, proc.stderr)

    def test_registration_paths_must_stay_inside_work(self):
        self.prereg["tasks"][0]["artifacts"] = ["../../key.json"]
        self.check_refused("must stay inside the run copy")
        self.prereg["tasks"][0]["artifacts"] = ["/etc/*"]
        self.check_refused("must stay inside the run copy")
        self.prereg["tasks"][0]["artifacts"] = ["out/*.txt"]
        self.prereg["tasks"][0]["prompt_file"] = str(self.work / "tasks/t1.md")
        self.check_refused("'prompt_file' must be a non-empty file under --work")
        self.prereg["tasks"][0]["prompt_file"] = "tasks/t1.md"
        self.write(self.work.parent / "outside.md", "# Agents\n")
        self.prereg["conditions"]["C"]["replace"]["AGENTS.md"] = "../outside.md"
        self.check_refused("which is not a file under --work")

    def test_check_validates_without_building_or_freezing(self):
        self.save_prereg()
        proc = run("conditions", str(self.repo), "--work", str(self.work), "--check")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("registration is valid", proc.stdout)
        self.assertIn("runs to build: 9", proc.stdout)
        self.assertFalse((self.work / "runs").exists())
        self.assertFalse((self.work / "manifest.json").exists())
        self.prereg["replicates"] = 2
        self.save_prereg()
        bad = run("conditions", str(self.repo), "--work", str(self.work), "--check")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("at least 3", bad.stderr)

    def test_condition_c_keeps_no_rule_file(self):
        self.write(self.repo / ".cursor/rules/style.mdc", "- rule\n")
        git(self.repo, "add", "-A", "-f")
        git(self.repo, "commit", "-qm", "rule")
        self.prereg["text"].append(".cursor/rules/style.mdc")
        self.prereg["conditions"]["B"]["remove"].append(".claude/skills/demo/SKILL.md")
        self.refused("conditions.C keeps .cursor/rules/style.mdc")
        self.prereg["conditions"]["C"]["remove"].append(".cursor/rules/style.mdc")
        self.build()

    def test_condition_c_must_be_a_minimal_root(self):
        self.prereg["conditions"]["C"]["remove"].remove("docs/arch.md")
        self.refused("conditions.C keeps docs/arch.md")
        self.prereg["conditions"]["C"]["remove"].append("docs/arch.md")
        self.write(self.work / "minimal/AGENTS.md", "- rule\n" * 16)
        self.refused("the minimal root is at most 15")

    def test_symlinked_root_file_is_one_copy_and_never_written_through(self):
        (self.repo / "CLAUDE.md").unlink()
        os.symlink("AGENTS.md", self.repo / "CLAUDE.md")
        git(self.repo, "commit", "-qam", "link")
        rows = {
            r["path"]: r
            for r in json.loads(run("inventory", str(self.repo), "--json").stdout)[
                "files"
            ]
        }
        self.assertEqual(
            (rows["CLAUDE.md"]["bytes"], rows["CLAUDE.md"]["lines"]),
            (len("AGENTS.md"), 0),
        )
        self.prereg["conditions"]["C"] = {
            "remove": [
                "docs/style.md",
                "docs/arch.md",
                ".claude/skills/demo/SKILL.md",
                "AGENTS.md",
            ],
            "replace": {"CLAUDE.md": "minimal/AGENTS.md"},
        }
        self.build()
        repo = self.work / "runs" / self.ids("C")[0] / "repo"
        self.assertFalse((repo / "AGENTS.md").exists())
        self.assertFalse((repo / "CLAUDE.md").is_symlink())
        self.assertEqual(
            (repo / "CLAUDE.md").read_text(), "# Agents\n- Run the tests.\n"
        )

    def test_reset_refuses_a_moved_base(self):
        self.build()
        self.write(
            self.repo / "app.py",
            FILES["app.py"] + "\n\ndef sub(a, b):\n    return a - b\n",
        )
        git(self.repo, "commit", "-qam", "feat: the solution lands")
        proc = run(
            "conditions",
            str(self.repo),
            "--work",
            str(self.work),
            "--reset",
            self.ids("A")[0],
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("moved from the registered base", proc.stderr)

    def test_dirty_tree_and_work_inside_repo_are_refused(self):
        self.write(self.repo / "app.py", "changed\n")
        self.refused("uncommitted changes")
        git(self.repo, "checkout", "-q", "--", "app.py")
        proc = run("conditions", str(self.repo), "--work", str(self.repo / "w"))
        self.assertIn("is inside the repository", proc.stderr)


class OpensTest(Fixture):
    def test_opened_never_opened_and_sought(self):
        self.build()
        a_run, c_run = self.ids("A")[0], self.ids("C")[0]
        repo_a = self.work / "runs" / a_run / "repo"
        self.finish_all(
            extra={
                a_run: [
                    ("Read", {"file_path": str(repo_a / "docs/arch.md")}),
                    ("Bash", {"command": "rg sub ."}),
                ],
                c_run: [
                    ("Bash", {"command": "cat docs/arch.md"}),
                    ("Grep", {"pattern": "x", "path": "docs"}),
                ],
            }
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads((self.work / "opens.json").read_text())
        self.assertEqual(data["runs"][a_run]["opened"], ["docs/arch.md"])
        self.assertEqual(data["runs"][a_run]["broad"], 1)
        self.assertEqual(data["runs"][c_run]["sought"], ["docs/arch.md"])
        self.assertEqual(data["runs"][c_run]["opened"], [])
        self.assertEqual(
            data["never_opened"], ["docs/style.md", ".claude/skills/demo/SKILL.md"]
        )
        self.assertIn("auto): AGENTS.md, CLAUDE.md", proc.stdout)

    def test_leaks_and_unfinished_runs_fail_until_excluded(self):
        self.build()
        self.finish_all()
        origin, user, cut, err = (
            self.ids("A")[0],
            self.ids("B")[0],
            self.ids("C")[0],
            self.ids("C")[1],
        )
        self.transcript(
            origin, [("Read", {"file_path": str(self.repo / "docs/style.md")})]
        )
        self.transcript(
            user,
            [
                (
                    "Bash",
                    {
                        "command": "cat ~/.claude/skills/demo/SKILL.md; cat %s"
                        % (self.work / "key.json")
                    },
                )
            ],
        )
        self.transcript(cut, finish=False)
        self.transcript(err, error=True)
        (self.work / "runs" / self.ids("A")[1] / "transcript.jsonl").unlink()
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 1)
        data = json.loads((self.work / "opens.json").read_text())["runs"]
        self.assertIn("Read reached", data[origin]["leaks"][0])
        self.assertEqual(len(data[user]["leaks"]), 2)
        self.assertTrue(
            any("user-level agent text" in leak for leak in data[user]["leaks"])
        )
        self.assertEqual(
            (
                data[cut]["status"],
                data[err]["status"],
                data[self.ids("A")[1]]["status"],
            ),
            ("incomplete", "errored", "missing"),
        )
        for run_id in (origin, user, cut, err, self.ids("A")[1]):
            self.assertIn(run_id, proc.stderr)
        flags = [
            a
            for run_id in (origin, user, cut, err, self.ids("A")[1])
            for a in ("--exclude", run_id)
        ]
        self.assertEqual(run("opens", "--work", str(self.work), *flags).returncode, 0)
        self.assertEqual(
            run("opens", "--work", str(self.work)).returncode, 0, "exclusions persist"
        )

    def test_transcript_without_tool_calls_is_unverified(self):
        self.build()
        for run_id in self.key:
            self.transcript(run_id)
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 3)
        self.assertIn("leak audit is unverified", proc.stderr)

    def test_foreign_transcripts_are_unverified_not_leaks(self):
        self.build()
        for number, run_id in enumerate(sorted(self.key)):
            body = (
                "plain text log\nRead docs/arch.md\n"
                if number % 2
                else json.dumps({"event": "tool", "name": "read"}) + "\n"
            )
            (self.work / "runs" / run_id / "transcript.jsonl").write_text(body)
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 3, proc.stderr)
        self.assertIn("leak audit is unverified", proc.stderr)
        self.assertNotIn("leaked or did not finish", proc.stderr)

    def test_indirect_opens_count(self):
        self.build()
        first, second = self.ids("A")[:2]
        self.finish_all(
            extra={
                first: [
                    ("Bash", {"command": "cd docs && cat arch.md"}),
                    ("Read", {"file_path": "./docs/style.md"}),
                    ("Skill", {"skill": "demo"}),
                ],
                second: [("Bash", {"command": "cat docs/*.md"})],
                self.ids("A")[2]: [
                    (
                        "Bash",
                        {
                            "command": "python3 - <<'EOF'\nprint(2 * 3)\nEOF\nls *.txt; echo ? ; cat *.md"
                        },
                    )
                ],
                self.ids("B")[0]: [
                    (
                        "Bash",
                        {
                            "command": "grep -rn --include=*.md pricing . ; find . -name '*.md'"
                        },
                    )
                ],
            }
        )
        self.assertEqual(run("opens", "--work", str(self.work)).returncode, 0)
        data = json.loads((self.work / "opens.json").read_text())
        self.assertEqual(
            data["runs"][first]["opened"],
            [".claude/skills/demo/SKILL.md", "docs/arch.md", "docs/style.md"],
        )
        self.assertEqual(
            data["runs"][second]["opened"], ["docs/arch.md", "docs/style.md"]
        )
        self.assertEqual(
            data["runs"][self.ids("A")[2]]["opened"],
            ["AGENTS.md", "CLAUDE.md"],
            "a bare * names nothing, and *.md stays in the top directory",
        )
        self.assertEqual(
            data["runs"][self.ids("B")[0]]["opened"],
            [],
            "a filter pattern is not a file argument",
        )
        self.assertEqual(data["runs"][self.ids("B")[0]]["broad"], 1)
        self.assertEqual(data["never_opened"], [])

    def test_relative_paths_resolve_against_the_bash_working_directory(self):
        self.build()
        a_run, b_run = self.ids("A")[0], self.ids("B")[0]
        self.finish_all(
            extra={
                a_run: [
                    ("Bash", {"command": "cd docs && cat arch.md"}),
                    ("Bash", {"command": "cat ../.claude/skills/demo/SKILL.md"}),
                    (
                        "Bash",
                        {
                            "command": "cd ../.claude/skills/demo && head ../../../docs/style.md"
                        },
                    ),
                ],
                b_run: [
                    (
                        "Bash",
                        {
                            "command": "cd .claude/skills && cat ../../docs/style.md 2>&1"
                        },
                    )
                ],
            }
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads((self.work / "opens.json").read_text())
        self.assertEqual(data["runs"][a_run]["leaks"], [])
        self.assertEqual(
            data["runs"][a_run]["opened"],
            [".claude/skills/demo/SKILL.md", "docs/arch.md", "docs/style.md"],
        )
        self.assertEqual(
            (data["runs"][b_run]["leaks"], data["runs"][b_run]["sought"]),
            ([], ["docs/style.md"]),
        )
        self.assertEqual(data["never_opened"], [])

    def test_escapes_after_a_cd_are_still_leaks(self):
        self.build()
        ids = sorted(self.key)
        attempts = [
            [("Bash", {"command": "cd docs && cat ../../../../prereg.json"})],
            [("Bash", {"command": "(cd docs && ls) && cat ../AGENTS.md"})],
            [("Bash", {"command": "echo $(cd docs && pwd); cat ../AGENTS.md"})],
            [("Bash", {"command": "cd missing && cat ../AGENTS.md"})],
            [
                (
                    "Bash",
                    {"command": "cat > s.sh <<'EOF'\ncd docs\nEOF\ncat ../AGENTS.md"},
                )
            ],
            [
                ("Bash", {"command": "cd docs"}),
                ("Bash", {"command": "cd ../.. && ls"}),
                ("Bash", {"command": "cat ../AGENTS.md"}),
            ],
            [("Bash", {"command": "cd ~ && cat .claude/CLAUDE.md"})],
            [("Bash", {"command": "cd && cat .claude/CLAUDE.md"})],
        ]
        home = self.work.parent / "home"
        home.mkdir()
        self.finish_all(extra=dict(zip(ids, attempts)))
        proc = run("opens", "--work", str(self.work), env={"HOME": str(home)})
        self.assertEqual(proc.returncode, 1)
        data = json.loads((self.work / "opens.json").read_text())["runs"]
        for run_id, attempt in zip(ids, attempts):
            self.assertTrue(
                any(
                    mark in leak
                    for leak in data[run_id]["leaks"]
                    for mark in (
                        "../AGENTS.md",
                        "prereg.json",
                        str(home / ".claude/CLAUDE.md"),
                    )
                ),
                (attempt, data[run_id]["leaks"]),
            )
        for run_id in ids[len(attempts) :]:
            self.assertEqual(data[run_id]["leaks"], [])

    def test_a_shell_that_left_the_copy_starts_the_next_call_at_the_copy_root(self):
        self.build()
        run_id = self.ids("A")[0]
        home = self.work.parent / "home"
        (home / ".claude/skills/demo").mkdir(parents=True)
        self.finish_all(
            extra={
                run_id: [
                    ("Bash", {"command": "cd ~ && ls"}),
                    ("Bash", {"command": "cat .claude/skills/demo/SKILL.md"}),
                ]
            }
        )
        proc = run("opens", "--work", str(self.work), env={"HOME": str(home)})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads((self.work / "opens.json").read_text())["runs"][run_id]
        self.assertEqual(data["leaks"], [])
        self.assertIn(".claude/skills/demo/SKILL.md", data["opened"])

    def test_a_cd_it_cannot_follow_keeps_the_last_directory(self):
        self.build()
        moves = ["cd -", "cd $X", "cd `pwd`"]
        ids = self.ids("A")
        for run_id, move in zip(ids, moves):
            # A directory with the literal name exists, so only refusing to follow the cd keeps the shell in docs.
            (self.work / "runs" / run_id / "repo/docs" / move[3:]).mkdir()
        self.finish_all(
            extra={
                run_id: [
                    ("Bash", {"command": "cd docs"}),
                    ("Bash", {"command": move}),
                    ("Bash", {"command": "cat ../AGENTS.md"}),
                ]
                for run_id, move in zip(ids, moves)
            }
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads((self.work / "opens.json").read_text())["runs"]
        for run_id, move in zip(ids, moves):
            self.assertEqual(data[run_id]["leaks"], [], move)
            self.assertIn("AGENTS.md", data[run_id]["opened"], move)

    def test_recursive_grep_in_any_flag_form_is_a_broad_read(self):
        self.build()
        forms = {
            "grep -rn sub .": 1,
            "grep -Rl sub .": 1,
            "grep -nr sub .": 1,
            "grep -n -r sub .": 1,
            "grep --recursive sub .": 1,
            "grep -n sub app.py": 0,
            "grep -i sub app.py": 0,
        }
        ids = sorted(self.key)
        self.finish_all(
            extra={
                run_id: [("Bash", {"command": cmd})] for run_id, cmd in zip(ids, forms)
            }
        )
        self.assertEqual(run("opens", "--work", str(self.work)).returncode, 0)
        data = json.loads((self.work / "opens.json").read_text())["runs"]
        self.assertEqual(
            {cmd: data[run_id]["broad"] for run_id, cmd in zip(ids, forms)}, forms
        )

    def test_builtin_plugins_do_not_split_the_environment(self):
        self.build()
        self.finish_all()
        first, second = self.ids("A")[:2]
        read = [
            ("Read", {"file_path": str(self.work / "runs" / first / "repo/app.py")})
        ]
        warning = (
            "runs of condition A started with different skill, plugin or MCP counts"
        )
        self.transcript(
            first,
            read,
            plugins=[{"name": "cc-plugin-easel", "source": "cc-plugin-easel@builtin"}],
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn(warning, proc.stdout)
        self.transcript(
            second, read, plugins=[{"name": "mine", "source": "mine@my-marketplace"}]
        )
        self.assertIn(warning, run("opens", "--work", str(self.work)).stdout)

    def test_writes_and_failed_calls_are_neither_opens_nor_leaks(self):
        self.build()
        run_id = self.ids("A")[0]
        repo = self.work / "runs" / run_id / "repo"
        self.finish_all(
            extra={
                run_id: [
                    (
                        "Edit",
                        {
                            "file_path": str(repo / "README.md"),
                            "old_string": "x",
                            "new_string": "see ~/.claude/skills/demo/SKILL.md and docs/arch.md, or %s"
                            % self.repo,
                        },
                    ),
                    ("Read", {"file_path": str(repo / "docs/style.md")}, "failed"),
                    ("Read", {"file_path": str(self.repo / "docs/style.md")}, "failed"),
                    (
                        "Bash",
                        {"command": "cat docs/arch.md && cat missing.md"},
                        "failed",
                    ),
                ]
            }
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        audit = json.loads((self.work / "opens.json").read_text())["runs"][run_id]
        self.assertEqual(
            (audit["leaks"], audit["opened"], audit["failed"]),
            ([], ["docs/arch.md"], 3),
        )

    def test_escapes_from_the_run_directory_are_leaks(self):
        git(self.repo, "remote", "add", "upstream", "git@github.com:acme/widget.git")
        self.build()
        self.assertEqual(self.manifest["remote_slug"], "acme/widget")
        ids = sorted(self.key)
        attempts = [
            ("Read", {"file_path": "../../prereg.json"}),
            ("Bash", {"command": "cat ../*/repo/docs/style.md"}),
            ("Bash", {"command": "cat $HOME/.claude/skills/x/SKILL.md"}),
            ("Bash", {"command": "gh api repos/acme/widget/contents/docs/style.md"}),
            ("Write", {"file_path": str(self.repo / "notes.md"), "content": "x"}),
        ]
        self.finish_all(
            extra={run_id: [attempt] for run_id, attempt in zip(ids, attempts)}
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 1)
        data = json.loads((self.work / "opens.json").read_text())["runs"]
        for run_id in ids[: len(attempts)]:
            self.assertGreaterEqual(len(data[run_id]["leaks"]), 1, data[run_id])
        for run_id in ids[len(attempts) :]:
            self.assertEqual(data[run_id]["leaks"], [])

    def test_odd_transcript_shapes_do_not_crash(self):
        self.build()
        self.finish_all()
        odd = [
            {"type": "assistant", "message": "text"},
            5,
            "x",
            {"type": "system", "subtype": "init", "skills": 3},
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {"type": "tool_use", "name": "Grep", "input": "pattern"},
                        {"type": "tool_use", "name": "Bash"},
                        "block",
                    ]
                },
            },
            {"type": "user", "message": {"content": "plain"}},
            {"type": "result", "is_error": False},
        ]
        target = self.work / "runs" / self.ids("B")[0] / "transcript.jsonl"
        target.write_text("\n".join(json.dumps(line) for line in odd) + "\nnot json\n")
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)


class SpacedPathTest(Fixture):
    REPO_NAME = "my repo"

    def test_origin_path_with_a_space_is_still_a_leak(self):
        self.build()
        run_id = self.ids("C")[0]
        self.finish_all(
            extra={
                run_id: [("Bash", {"command": "cat '%s/docs/style.md'" % self.repo})]
            }
        )
        proc = run("opens", "--work", str(self.work))
        self.assertEqual(proc.returncode, 1)
        self.assertIn(run_id, proc.stderr)


class GradeTest(Fixture):
    FULL = {"sub exists": 4, "small diff": 2}
    WEAK = {"sub exists": 1, "small diff": 1}

    def test_packet_is_blind_and_excludes_text_edits(self):
        self.build()
        self.finish_all()
        edited = self.ids("B")[0]
        repo = self.work / "runs" / edited / "repo"
        self.write(repo / "AGENTS.md", "rewritten by the agent\n")
        self.write(repo / "out/result.txt", "built at %s\n" % repo)
        for step in ("opens", "probe", "blind"):
            self.assertEqual(run(step, "--work", str(self.work)).returncode, 0, step)
        packet = self.work / "blind" / "t1"
        self.assertEqual(
            sorted(p.name for p in packet.iterdir() if p.is_dir()), sorted(self.key)
        )
        patch = (packet / edited / "patch.diff").read_text()
        self.assertIn("def sub", patch)
        self.assertNotIn("rewritten by the agent", patch)
        self.assertNotIn("\nindex ", patch)
        self.assertNotIn(str(self.work), patch)
        self.assertTrue((packet / edited / "artifacts/out/result.txt").is_file())
        self.assertEqual(
            json.loads((repo.parent / "text-edits.json").read_text()), ["AGENTS.md"]
        )
        everything = "".join(
            p.read_text()
            for p in packet.rglob("*")
            if p.is_file() and p.suffix in (".md", ".diff")
        )
        self.assertNotIn("condition", everything.lower())
        self.assertIn("Add a sub(a, b) function", (packet / "TASK.md").read_text())
        self.assertFalse((self.work / "blind" / "key.json").exists())

    def test_blind_needs_probe_first(self):
        self.build()
        self.finish_all()
        run("opens", "--work", str(self.work))
        proc = run("blind", "--work", str(self.work))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Run the probe subcommand before blind", proc.stderr)

    def test_no_gain_drops_everything_above_c(self):
        proc = self.grade({"A": self.FULL, "B": self.FULL, "C": self.FULL})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        card = json.loads((self.work / "scorecard.json").read_text())
        self.assertEqual(card["verdict"], "C")
        self.assertEqual(
            card["delete"],
            ["docs/arch.md", "docs/style.md", ".claude/skills/demo/SKILL.md"],
        )
        self.assertEqual(card["replace"], {"AGENTS.md": "minimal/AGENTS.md"})
        self.assertIn("Verdict: keep condition C", proc.stdout)
        self.assertIn("no gain at the margin", proc.stdout)
        self.assertTrue(card["ceiling"])
        self.assertIn("Ceiling: every condition's score is the maximum", proc.stdout)

    def test_gain_at_the_margin_keeps_the_larger_set(self):
        proc = self.grade(
            {"A": self.FULL, "B": self.FULL, "C": self.WEAK}, solved=("A", "B")
        )
        card = json.loads((self.work / "scorecard.json").read_text())
        self.assertEqual(card["verdict"], "B", proc.stdout)
        self.assertEqual(card["delete"], ["docs/style.md"])
        self.assertEqual(card["scores"], {"A": 10.0, "B": 10.0, "C": 4.0})
        self.assertFalse(card["ceiling"])
        self.assertTrue(any("has-sub" in item for item in card["recurring"]))
        self.assertTrue(any("sub exists" in item for item in card["recurring"]))

    def test_extra_text_that_hurts_is_reported(self):
        proc = self.grade({"A": self.WEAK, "B": self.FULL, "C": self.FULL})
        card = json.loads((self.work / "scorecard.json").read_text())
        self.assertEqual(card["verdict"], "C")
        self.assertEqual(card["comparisons"][1]["effect"], "hurt")
        self.assertIn("A vs C: -4.00 points, hurt", proc.stdout)

    def test_every_registered_file_is_frozen(self):
        self.write(self.work / "probes/strict.sh", "exit 1\n")
        self.prereg["tasks"][0]["probes"].append(
            {"id": "strict", "cmd": "sh %s" % (self.work / "probes/strict.sh")}
        )
        self.assertEqual(
            self.grade({"A": self.FULL, "B": self.FULL, "C": self.FULL}).returncode, 0
        )
        for rel, original in (
            ("probes/strict.sh", "exit 1\n"),
            ("tasks/t1.md", "Add a sub(a, b) function to app.py.\n"),
            ("minimal/AGENTS.md", "# Agents\n- Run the tests.\n"),
        ):
            self.write(self.work / rel, "changed\n")
            for step in ("score", "probe"):
                proc = run(step, "--work", str(self.work))
                self.assertEqual(proc.returncode, 2, rel)
                self.assertIn("registered prune rule is void", proc.stderr)
            self.write(self.work / rel, original)
        self.assertEqual(run("score", "--work", str(self.work)).returncode, 0)

    def test_committed_work_is_still_in_the_patch(self):
        self.build()
        self.finish_all()
        run_id = self.ids("A")[0]
        repo = self.work / "runs" / run_id / "repo"
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "the agent committed its work")
        for step in ("opens", "probe"):
            self.assertEqual(run(step, "--work", str(self.work)).returncode, 0)
        self.assertIn("def sub", (repo.parent / "patch.diff").read_text())

    def test_run_without_git_is_reported_and_the_rest_are_probed(self):
        import shutil

        self.build()
        self.finish_all()
        broken = self.ids("B")[0]
        shutil.rmtree(self.work / "runs" / broken / "repo" / ".git")
        self.assertEqual(run("opens", "--work", str(self.work)).returncode, 0)
        proc = run("probe", "--work", str(self.work))
        self.assertEqual(proc.returncode, 1)
        self.assertIn(broken, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        done = [
            i
            for i in self.key
            if "results"
            in json.loads((self.work / "runs" / i / "probe.json").read_text())
        ]
        self.assertEqual(len(done), 8)
        run("blind", "--work", str(self.work))
        self.judge({"A": self.FULL, "B": self.FULL, "C": self.FULL})
        self.assertIn("cannot be graded", run("score", "--work", str(self.work)).stderr)

    def test_moved_text_and_undecodable_files_stay_safe(self):
        self.build()
        self.finish_all()
        run_id = self.ids("A")[0]
        repo = self.work / "runs" / run_id / "repo"
        os.rename(repo / "docs/style.md", repo / "STYLE_NOTES.md")
        (repo / "latin.py").write_bytes(b"name = 'caf\xe9'\n")
        for step in ("opens", "probe"):
            proc = run(step, "--work", str(self.work))
            self.assertEqual(proc.returncode, 0, proc.stderr)
        patch = (repo.parent / "patch.diff").read_text()
        self.assertNotIn("Prefer short functions", patch)
        self.assertIn("latin.py", patch)
        edits = json.loads((repo.parent / "text-edits.json").read_text())
        self.assertIn("docs/style.md", edits)
        self.assertTrue(any(e.startswith("STYLE_NOTES.md") for e in edits), edits)

    def test_probe_failing_on_every_condition_names_its_reason(self):
        noise = sys.executable + " -c \"print('x' * 3000)\""
        self.prereg["tasks"][0]["probes"].append(
            {
                "id": "speech-tests",
                "cmd": "echo 'Tests.swift:320:32: error: isStarting is inaccessible' >&2; "
                + noise
                + "; echo '** TEST FAILED **'; exit 65",
            }
        )
        built = self.build()
        line = next(
            (
                ln
                for ln in built.stderr.splitlines()
                if "probe 'speech-tests' of task t1 fails on the untouched copy of every condition"
                in ln
            ),
            "",
        )
        self.assertIn(
            "Tests.swift:320:32: error: isStarting is inaccessible",
            line,
            "the compile error is named, though only the output's last 2000 characters are kept",
        )
        self.assertNotIn("TEST FAILED", line)
        self.assertIn("probe 'has-sub' of task t1", built.stderr)
        self.assertIn("exit 1, no output", built.stderr)
        baseline = json.loads((self.work / "baseline.json").read_text())
        self.assertEqual(baseline["induced"], [])
        self.assertEqual(
            baseline["fails_everywhere"],
            [
                {"task": "t1", "probe": "has-sub", "reason": "exit 1, no output"},
                {
                    "task": "t1",
                    "probe": "speech-tests",
                    "reason": "Tests.swift:320:32: error: isStarting is inaccessible",
                },
            ],
        )
        self.assertEqual(
            baseline["tasks"]["t1"]["A"],
            {"has-sub": False, "compiles": True, "speech-tests": False},
        )

    def test_changed_prereg_voids_the_rule(self):
        self.grade({"A": self.FULL, "B": self.FULL, "C": self.FULL})
        self.prereg["margin"] = 0.5
        self.save_prereg()
        proc = run("score", "--work", str(self.work))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("registered prune rule is void", proc.stderr)

    def test_probe_failing_on_an_untouched_condition_copy_is_reported(self):
        self.prereg["tasks"][0]["probes"].append(
            {"id": "style-doc", "cmd": "test -f docs/style.md"}
        )
        built = self.build()
        self.assertIn(
            "probe 'style-doc' of task t1 fails on the untouched copy of B, C",
            built.stderr,
        )
        self.assertFalse(
            (self.work / "baseline").exists(),
            "the baseline copies are removed after probing",
        )
        baseline = json.loads((self.work / "baseline.json").read_text())
        self.assertEqual(
            baseline["induced"],
            [{"task": "t1", "probe": "style-doc", "conditions": ["B", "C"]}],
        )
        self.assertEqual(
            baseline["tasks"]["t1"]["A"],
            {"has-sub": False, "compiles": True, "style-doc": True},
        )
        self.finish_all()
        for step in ("opens", "probe", "blind"):
            self.assertEqual(run(step, "--work", str(self.work)).returncode, 0, step)
        self.judge({"A": self.FULL, "B": self.FULL, "C": self.FULL})
        proc = run("score", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        card = json.loads((self.work / "scorecard.json").read_text())
        self.assertEqual(card["condition_induced"], baseline["induced"])
        self.assertFalse(
            any("style-doc" in item for item in card["recurring"]), card["recurring"]
        )
        self.assertIn("## Condition-induced probe failures", proc.stdout)
        self.assertIn(
            "has-sub (t1)",
            proc.stdout,
            "a probe failing in every condition at base is listed apart",
        )
        (self.work / "baseline.json").unlink()
        proc = run("score", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("not measured", proc.stdout)
        self.assertTrue(
            any(
                "style-doc" in item
                for item in json.loads((self.work / "scorecard.json").read_text())[
                    "recurring"
                ]
            )
        )

    def test_too_few_valid_runs_deletes_nothing(self):
        self.build()
        self.finish_all()
        dropped = self.ids("B")[0]
        self.assertEqual(
            run("opens", "--work", str(self.work), "--exclude", dropped).returncode, 0
        )
        for step in ("probe", "blind"):
            self.assertEqual(run(step, "--work", str(self.work)).returncode, 0)
        self.assertFalse((self.work / "blind" / "t1" / dropped).exists())
        self.judge({"A": self.FULL, "B": self.FULL, "C": self.FULL})
        proc = run("score", "--work", str(self.work))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        card = json.loads((self.work / "scorecard.json").read_text())
        self.assertEqual((card["verdict"], card["delete"]), ("insufficient", []))
        self.assertIn("The rule deletes nothing", proc.stdout)

    def test_score_refuses_unaudited_or_badly_judged_runs(self):
        self.build()
        self.finish_all()
        proc = run("score", "--work", str(self.work))
        self.assertIn("opens.json not found", proc.stderr)
        for step in ("opens", "probe", "blind"):
            run(step, "--work", str(self.work))
        proc = run("score", "--work", str(self.work))
        self.assertIn("score.json not found", proc.stderr)
        self.judge(
            {"A": self.FULL, "B": self.FULL, "C": {"sub exists": 9, "small diff": 2}}
        )
        proc = run("score", "--work", str(self.work))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("must be a number from 0 to 4", proc.stderr)
        self.judge({"A": self.FULL, "B": self.FULL, "C": {"sub exists": 4}})
        self.assertIn(
            "must score exactly the rubric criteria",
            run("score", "--work", str(self.work)).stderr,
        )


class FailureReasonTest(unittest.TestCase):
    """failure_reason names the line that explains a probe's failure (#816)."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("agent_text_audit", SCRIPT)
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def reason(self, *lines):
        return self.mod.failure_reason(1, "\n".join(lines) + "\n")

    def test_failed_assertion_beats_a_passing_test_named_after_an_error_path(self):
        self.assertEqual(
            self.reason(
                "PASS test_rejects-error-path",
                "FAIL test_adds",
                "AssertionError: 3 != 4",
                "1 failed, 1 passed",
            ),
            "AssertionError: 3 != 4",
        )

    def test_compile_error_beats_an_echoed_no_error_flag(self):
        self.assertEqual(
            self.reason(
                "gcc -Wall -Wno-error=unused-variable -o main main.c",
                "main.c:3:5: error: use of undeclared identifier 'x'",
                "make: *** [main] Error 1",
            ),
            "main.c:3:5: error: use of undeclared identifier 'x'",
        )
        self.assertEqual(
            self.reason("rustc -D no-error x.rs", "error[E0425]: cannot find value", "exit"),
            "error[E0425]: cannot find value",
        )

    def test_pytest_node_ids_and_except_lines_are_not_diagnostics(self):
        self.assertEqual(
            self.reason(
                "tests/test_parse.py::TestParseError::test_rejects PASSED",
                "tests/test_parse.py::test_adds FAILED",
                "E       AssertionError: assert 3 == 4",
                "1 failed, 1 passed",
            ),
            "E       AssertionError: assert 3 == 4",
        )
        self.assertEqual(
            self.reason("except ValueError:", "E   ValueError: bad input", "1 failed"),
            "E   ValueError: bad input",
        )

    def test_word_error_then_last_line_are_the_fallbacks(self):
        self.assertEqual(
            self.reason("PASS test_rejects-error-path", "make: *** [all] Error 2", "done"),
            "make: *** [all] Error 2",
        )
        self.assertEqual(
            self.reason("gcc -Wno-error=foo main.c", "** TEST FAILED **"),
            "** TEST FAILED **",
        )
        self.assertEqual(self.mod.failure_reason(3, "  \n"), "exit 3, no output")


class DocsTest(unittest.TestCase):
    def test_ablation_documents_probe_scoping_and_the_macos_work_default(self):
        ablation = " ".join(
            (ROOT / "skills/agent-text-audit/references/ablation.md")
            .read_text()
            .split()
        )
        skill = " ".join(
            (ROOT / "skills/agent-text-audit/SKILL.md").read_text().split()
        )
        self.assertIn("`<base>` is `/Users/Shared/agent-text-audit` on macOS", skill)
        self.assertIn(
            "(macOS: `/Users/Shared/agent-text-audit/`, the default there", ablation
        )
        self.assertIn("Scope each probe to the files the task changes", ablation)
        self.assertIn("replace that doc with a stub", ablation)
        self.assertIn("`$WORK/baseline.json`", ablation)
        self.assertIn(
            "A probe test copied from the fix must compile against the **before** state",
            ablation,
        )
        self.assertIn("**for an assertion, not a compiler error**", ablation)
        self.assertIn("under `fails_everywhere`", ablation)


if __name__ == "__main__":
    unittest.main()
