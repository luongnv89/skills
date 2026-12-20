#!/usr/bin/env python3
"""Tests for issue-resolver-all: the wave planner and the skill's contracts.

Run directly (stdlib unittest only):
    python3 -m unittest discover -s meta/issue-resolver-all/tests -p 'test_*.py'
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[3] / "skills" / "issue-resolver-all"
SKILL_MD = SKILL_DIR / "SKILL.md"
WAVES = SKILL_DIR / "scripts" / "waves.py"
REFS = SKILL_DIR / "references"


def issue(number, status="ready", blocked_by=(), files=(), title=None):
    return {
        "number": number,
        "title": title or f"Issue {number}",
        "status": status,
        "blocked_by": list(blocked_by),
        "affected_files": list(files),
    }


def payload(issues, order=None, co_dependent=(), circular=()):
    return {
        "version": 1,
        "updated": "2026-12-17T20:00:00Z",
        "issues": issues,
        "summary": {
            "suggested_order": order or [i["number"] for i in issues],
            "co_dependent": [list(p) for p in co_dependent],
            "circular_deps": [list(c) for c in circular],
        },
    }


class WavesCase(unittest.TestCase):
    def run_waves(self, data, *args, raw=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "triage.json"
            path.write_text(raw if raw is not None else json.dumps(data), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(WAVES), str(path), *args],
                capture_output=True,
                text=True,
                check=False,
            )

    def plan(self, data, *args):
        result = self.run_waves(data, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def gate(self, data, wave, closed, *args, plan_args=()):
        """Save a plan, then gate one wave of the saved plan."""
        saved = self.run_waves(data, *plan_args)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        result = self.run_waves(None, "--wave", str(wave), "--closed", closed, *args, raw=saved.stdout)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    @staticmethod
    def session_lists(wave):
        return [s["issues"] for s in wave["sessions"]]


# ============================================================================
# Plan mode: dependency levels become waves
# ============================================================================


class PlanWaves(WavesCase):
    def test_blocker_puts_issue_in_a_later_wave(self):
        out = self.plan(payload([issue(1), issue(2, "blocked", [1]), issue(3, "blocked", [2])]))
        self.assertEqual([w["wave"] for w in out["waves"]], [1, 2, 3])
        self.assertEqual(self.session_lists(out["waves"][0]), [[1]])
        self.assertEqual(self.session_lists(out["waves"][1]), [[2]])
        self.assertEqual(self.session_lists(out["waves"][2]), [[3]])
        self.assertEqual(out["waves"][2]["blockers"], [2])

    def test_independent_issues_run_as_parallel_sessions(self):
        out = self.plan(payload([issue(1, files=["a.py"]), issue(2, files=["b.py"]), issue(3)]))
        self.assertEqual(self.session_lists(out["waves"][0]), [[1], [2], [3]])
        self.assertEqual(out["totals"], {"planned": 3, "excluded": 0, "waves": 1, "sessions": 3})

    def test_shared_file_keeps_issues_in_one_session(self):
        out = self.plan(
            payload([issue(1, files=["a.py", "b.py"]), issue(2, files=["c.py"]), issue(3, files=["b.py"])])
        )
        self.assertEqual(self.session_lists(out["waves"][0]), [[1, 3], [2]])

    def test_co_dependent_pair_shares_a_session(self):
        out = self.plan(payload([issue(1), issue(2), issue(3)], co_dependent=[(1, 3)]))
        self.assertEqual(self.session_lists(out["waves"][0]), [[1, 3], [2]])

    def test_sessions_follow_the_suggested_order(self):
        out = self.plan(payload([issue(1), issue(2), issue(3)], order=[3, 1, 2]))
        self.assertEqual(self.session_lists(out["waves"][0]), [[3], [1], [2]])

    def test_max_sessions_packs_into_the_least_loaded_session(self):
        data = payload(
            [issue(1, files=["a"]), issue(2, files=["a"]), issue(3), issue(4), issue(5)]
        )
        out = self.plan(data, "--max-sessions", "2")
        lists = self.session_lists(out["waves"][0])
        self.assertEqual(len(lists), 2)
        self.assertEqual(sorted(n for group in lists for n in group), [1, 2, 3, 4, 5])
        self.assertTrue(any({1, 2} <= set(group) for group in lists), lists)
        self.assertLessEqual(abs(len(lists[0]) - len(lists[1])), 1)

    def test_external_blocker_is_listed_for_the_live_gate(self):
        out = self.plan(payload([issue(1, "blocked", [99])]))
        self.assertEqual(self.session_lists(out["waves"][0]), [[1]])
        self.assertEqual(out["waves"][0]["blockers"], [99])


# ============================================================================
# Plan mode: what the plan leaves out, and why
# ============================================================================


class PlanExclusions(WavesCase):
    def reasons(self, out):
        return {item["issue"]: item["reason"] for item in out["excluded"]}

    def test_unclear_and_maybe_fixed_are_excluded(self):
        out = self.plan(payload([issue(1, "unclear"), issue(2, "maybe-fixed"), issue(3, "stale")]))
        reasons = self.reasons(out)
        self.assertIn("clarification", reasons[1])
        self.assertIn("already be fixed", reasons[2])
        self.assertEqual(self.session_lists(out["waves"][0]), [[3]])

    def test_exclusion_spreads_to_dependents(self):
        out = self.plan(payload([issue(1, "unclear"), issue(2, "blocked", [1]), issue(3, "blocked", [2])]))
        reasons = self.reasons(out)
        self.assertEqual(reasons[2], "blocked by #1, which is excluded")
        self.assertEqual(reasons[3], "blocked by #2, which is excluded")
        self.assertEqual(out["waves"], [])

    def test_listed_cycle_is_excluded(self):
        data = payload(
            [issue(1, "blocked", [2]), issue(2, "blocked", [1]), issue(3)], circular=[(1, 2, 1)]
        )
        out = self.plan(data)
        self.assertEqual(set(self.reasons(out)), {1, 2})
        self.assertEqual(self.session_lists(out["waves"][0]), [[3]])

    def test_unlisted_cycle_is_still_excluded(self):
        out = self.plan(payload([issue(1, "blocked", [2]), issue(2, "blocked", [1]), issue(3)]))
        self.assertEqual(set(self.reasons(out)), {1, 2})
        self.assertIn("circular", self.reasons(out)[1])

    def test_skip_labels_exclude_claimed_issues_and_their_dependents(self):
        data = payload([issue(1), issue(2, "blocked", [1]), issue(3)])
        data["issues"][0]["labels"] = ["bug", "agent:working"]
        out = self.plan(
            data, "--skip-labels", '["wontfix", "blocked"]', "--skip-labels", '"agent:working"', "--skip-labels", ""
        )
        reasons = self.reasons(out)
        self.assertIn("'agent:working'", reasons[1])
        self.assertEqual(reasons[2], "blocked by #1, which is excluded")
        self.assertEqual(self.session_lists(out["waves"][0]), [[3]])

    def test_skip_labels_accept_a_comma_list_and_match_exactly(self):
        data = payload([issue(1), issue(2)])
        data["issues"][0]["labels"] = ["Blocked"]
        data["issues"][1]["labels"] = ["do-not-merge"]
        out = self.plan(data, "--skip-labels", "blocked,do-not-merge")
        self.assertEqual(set(self.reasons(out)), {2})  # exact, case-sensitive

    def test_include_brings_back_only_status_exclusions(self):
        data = payload([issue(1, "maybe-fixed"), issue(2, "unclear"), issue(3, "blocked", [1])])
        data["issues"][1]["labels"] = ["agent:working"]
        out = self.plan(data, "--include", "1,2", "--skip-labels", "agent:working")
        self.assertEqual(set(self.reasons(out)), {2})  # a skip label still wins
        self.assertEqual([w["wave"] for w in out["waves"]], [1, 2])
        self.assertIn("--include 1", self.reasons(self.plan(payload([issue(1, "maybe-fixed")])))[1])

    def test_include_of_an_unknown_issue_exits_3(self):
        result = self.run_waves(payload([issue(1)]), "--include", "99")
        self.assertEqual(result.returncode, 3)
        self.assertIn("#99", result.stderr)

    def test_every_issue_is_planned_or_excluded(self):
        data = payload([issue(1), issue(2, "unclear"), issue(3, "blocked", [1]), issue(4, "weird")])
        out = self.plan(data)
        planned = {n for w in out["waves"] for s in w["sessions"] for n in s["issues"]}
        excluded = {item["issue"] for item in out["excluded"]}
        self.assertEqual(planned | excluded, {1, 2, 3, 4})
        self.assertFalse(planned & excluded)

    def test_empty_backlog_has_no_wave(self):
        out = self.plan(payload([]))
        self.assertEqual(out["waves"], [])
        self.assertEqual(out["totals"]["planned"], 0)


# ============================================================================
# Wave mode: the live gate
# ============================================================================


class WaveGate(WavesCase):
    DATA = payload(
        [issue(1, files=["a"]), issue(2, files=["b"]), issue(3, "blocked", [1]), issue(4, "blocked", [2, 99])]
    )

    def test_open_blocker_holds_the_issue(self):
        out = self.gate(self.DATA, 2, "1")
        self.assertEqual(self.session_lists(out), [[3]])
        self.assertEqual(out["held"], [{"issue": 4, "reason": "blocker #2, #99 still open"}])

    def test_all_blockers_closed_releases_the_issue(self):
        out = self.gate(self.DATA, 2, "1,2,#99")
        self.assertEqual(self.session_lists(out), [[3], [4]])
        self.assertEqual(out["held"], [])

    def test_closed_issue_is_dropped(self):
        out = self.gate(self.DATA, 1, "2")
        self.assertEqual(self.session_lists(out), [[1]])
        self.assertEqual(out["dropped"], [{"issue": 2, "reason": "already closed"}])

    def test_nothing_closed_holds_the_whole_wave(self):
        out = self.gate(self.DATA, 2, "")
        self.assertEqual(out["sessions"], [])
        self.assertEqual({item["issue"] for item in out["held"]}, {3, 4})

    def test_gate_keeps_the_saved_plans_exclusions_and_session_cap(self):
        data = payload([issue(1), issue(2), issue(3), issue(4, "unclear")])
        data["issues"][1]["labels"] = ["agent:working"]
        out = self.gate(data, 1, "", plan_args=("--max-sessions", "1", "--skip-labels", '"agent:working"'))
        self.assertEqual(self.session_lists(out), [[1, 3]])  # #2 claimed, #4 unclear, one session

    def test_gate_can_lower_the_session_count(self):
        out = self.gate(payload([issue(1), issue(2), issue(3)]), 1, "", "--max-sessions", "2")
        self.assertEqual(len(out["sessions"]), 2)

    def test_gate_needs_a_saved_plan(self):
        result = self.run_waves(self.DATA, "--wave", "1", "--closed", "")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not a saved plan", result.stderr)

    def test_saved_plan_prints_again_as_text(self):
        saved = self.run_waves(self.DATA)
        text = self.run_waves(None, "--text", raw=saved.stdout)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout, self.run_waves(self.DATA, "--text").stdout)
        again = self.run_waves(None, raw=saved.stdout)
        self.assertEqual(again.returncode, 2)
        self.assertIn("saved plan", again.stderr)


# ============================================================================
# Scope: --issues plans a list instead of the whole backlog
# ============================================================================


class Scope(WavesCase):
    DATA = payload(
        [issue(1), issue(2, "blocked", [1]), issue(3), issue(4, "unclear"), issue(5, "blocked", [3])]
    )

    @staticmethod
    def planned(out):
        return [n for w in out["waves"] for s in w["sessions"] for n in s["issues"]]

    @staticmethod
    def reasons(out):
        return {item["issue"]: item["reason"] for item in out["excluded"]}

    def test_only_listed_issues_are_planned(self):
        out = self.plan(self.DATA, "--issues", "1,2")
        self.assertEqual(self.planned(out), [1, 2])
        self.assertEqual([w["wave"] for w in out["waves"]], [1, 2])  # the dependency still orders them
        self.assertEqual(out["excluded"], [])  # unlisted issues are counted, not listed
        self.assertEqual(out["scope"], {"listed": [1, 2], "left_out": 3, "ahead": []})
        self.assertEqual(sorted(out["graph"]["issues"]), ["1", "2"])

    def test_no_flag_plans_the_whole_backlog(self):
        out = self.plan(self.DATA)
        self.assertIsNone(out["scope"])
        self.assertEqual(sorted(self.planned(out)), [1, 2, 3, 5])
        self.assertNotIn("Scope:", self.run_waves(self.DATA, "--text").stdout)

    def test_open_unlisted_blocker_is_named_and_not_waited_for(self):
        # triage's blocked_by is mostly shared-file ordering, and #3 is not worked in this run
        out = self.plan(self.DATA, "--issues", "1,5")
        self.assertEqual(self.session_lists(out["waves"][0]), [[1], [5]])
        self.assertEqual(out["excluded"], [])
        self.assertEqual(out["scope"]["ahead"], [{"issue": 5, "after": [3]}])
        self.assertNotIn(3, self.planned(out))  # the blocker is never added to the scope

    def test_live_gate_does_not_hold_an_issue_for_an_unlisted_blocker(self):
        out = self.plan(self.DATA, "--issues", "1,5")
        self.assertEqual(out["graph"]["issues"]["5"]["blocked_by"], [])
        self.assertEqual(out["waves"][0]["blockers"], [])
        gate = self.gate(self.DATA, 1, "", plan_args=("--issues", "1,5"))
        self.assertEqual(self.session_lists(gate), [[1], [5]])
        self.assertEqual(gate["held"], [])

    def test_order_among_listed_issues_survives_an_unlisted_blocker(self):
        data = payload([issue(1), issue(2, "blocked", [1]), issue(3, "blocked", [2, 99])])
        out = self.plan(data, "--issues", "2,3")
        self.assertEqual([self.session_lists(w) for w in out["waves"]], [[[2]], [[3]]])
        self.assertEqual(out["scope"]["ahead"], [{"issue": 2, "after": [1]}])
        self.assertEqual(out["waves"][1]["blockers"], [2, 99])  # listed and external blockers stay

    def test_listed_excluded_blocker_still_excludes_its_listed_dependent(self):
        data = payload([issue(4, "unclear"), issue(6, "blocked", [4]), issue(7, "blocked", [4])])
        out = self.plan(data, "--issues", "4,6")
        self.assertEqual(out["waves"], [])
        self.assertEqual(self.reasons(out)[6], "blocked by #4, which is excluded")
        self.assertEqual(out["scope"]["ahead"], [])
        alone = self.plan(data, "--issues", "6")  # without #4 in the list, #6 runs and says so
        self.assertEqual(self.planned(alone), [6])
        self.assertEqual(alone["scope"]["ahead"], [{"issue": 6, "after": [4]}])

    def test_blocker_outside_the_payload_still_goes_to_the_live_gate(self):
        out = self.plan(payload([issue(1, "blocked", [99]), issue(2)]), "--issues", "1")
        self.assertEqual(self.planned(out), [1])
        self.assertEqual(out["waves"][0]["blockers"], [99])

    def test_scope_does_not_override_status_or_labels(self):
        data = payload([issue(1), issue(2), issue(4, "unclear")])
        data["issues"][1]["labels"] = ["agent:working"]
        out = self.plan(data, "--issues", "1,2,4", "--skip-labels", "agent:working")
        self.assertEqual(self.planned(out), [1])
        self.assertIn("--include 4", self.reasons(out)[4])
        self.assertIn("'agent:working'", self.reasons(out)[2])
        again = self.plan(data, "--issues", "1,4", "--include", "4")
        self.assertEqual(sorted(self.planned(again)), [1, 4])

    def test_listed_number_the_payload_lacks_is_excluded_not_fatal(self):
        out = self.plan(self.DATA, "--issues", "1,99")
        self.assertEqual(self.planned(out), [1])
        self.assertEqual(
            out["excluded"],
            [
                {
                    "issue": 99,
                    "status": "not-found",
                    "title": "",
                    "reason": "not an open issue in the triage payload: "
                    "closed, a pull request, or a wrong number",
                }
            ],
        )
        self.assertEqual(out["totals"]["excluded"], 1)

    def test_no_listed_number_in_the_payload_is_a_plan_with_no_wave(self):
        out = self.plan(self.DATA, "--issues", "98,99")
        self.assertEqual(out["waves"], [])
        self.assertEqual([item["issue"] for item in out["excluded"]], [98, 99])
        self.assertEqual({item["status"] for item in out["excluded"]}, {"not-found"})

    def test_all_plans_the_whole_backlog_like_no_flag(self):
        self.assertEqual(self.plan(self.DATA, "--issues", "all"), self.plan(self.DATA))
        self.assertEqual(self.plan(self.DATA, "--issues", " ALL "), self.plan(self.DATA))

    def test_include_outside_the_scope_exits_3(self):
        result = self.run_waves(self.DATA, "--issues", "1,2", "--include", "4")
        self.assertEqual(result.returncode, 3)
        self.assertIn("--issues does not list: #4", result.stderr)

    def test_empty_or_malformed_list_exits_2_and_never_widens(self):
        # an unassigned shell variable arrives as "": it must stop, not plan every open issue
        for value in ("", " , ", "abc", "12-15", "all,12", chr(178)):  # chr(178): superscript two
            with self.subTest(value=value):
                result = self.run_waves(self.DATA, f"--issues={value}")
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertTrue(result.stderr.startswith("Error: --issues"), result.stderr)
                self.assertEqual(result.stdout, "")

    def test_list_accepts_hashes_commas_and_spaces(self):
        out = self.plan(self.DATA, "--issues=#1, 2 3")
        self.assertEqual(out["scope"]["listed"], [1, 2, 3])

    def test_cycle_counts_only_when_every_member_is_listed(self):
        for circular in ((), ((1, 2, 1),)):
            with self.subTest(circular=circular):
                data = payload(
                    [issue(1, "blocked", [2]), issue(2, "blocked", [1]), issue(3)], circular=circular
                )
                out = self.plan(data, "--issues", "1,3")
                self.assertEqual(sorted(self.planned(out)), [1, 3])
                self.assertEqual(out["scope"]["ahead"], [{"issue": 1, "after": [2]}])
                whole = self.plan(data, "--issues", "1,2,3")
                self.assertEqual(self.planned(whole), [3])
                self.assertEqual(set(self.reasons(whole)), {1, 2})

    def test_gate_and_text_keep_the_saved_scope(self):
        saved = self.run_waves(self.DATA, "--issues", "1,2,5")
        self.assertEqual(saved.returncode, 0, saved.stderr)
        text = self.run_waves(None, "--text", raw=saved.stdout).stdout
        self.assertIn("Scope: --issues #1, #2, #5 · 2 other open issue(s) left out", text)
        self.assertIn("Not waited for (open, not in --issues)", text)
        self.assertIn("#5  runs without #3, which triage orders first", text)
        gate = self.run_waves(None, "--wave", "1", "--closed", "", raw=saved.stdout)
        self.assertEqual(self.session_lists(json.loads(gate.stdout)), [[1], [5]])
        for args in (
            ["--wave", "1", "--closed", "", "--issues", "1"],
            ["--text", "--issues", "1"],
            ["--text", "--issues", "all"],
        ):
            with self.subTest(args=args):
                result = self.run_waves(None, *args, raw=saved.stdout)
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr.startswith("Error: "), result.stderr)


# ============================================================================
# Errors say what went wrong, which input, and how to fix it
# ============================================================================


class Errors(WavesCase):
    def test_missing_file_exits_3_with_a_fix(self):
        result = subprocess.run(
            [sys.executable, str(WAVES), "/nonexistent/triage.json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn("/nonexistent/triage.json", result.stderr)
        self.assertIn("issue-triage", result.stderr)

    def test_malformed_json_exits_3(self):
        result = self.run_waves(None, raw="{not json")
        self.assertEqual(result.returncode, 3)
        self.assertIn("not readable JSON", result.stderr)

    def test_missing_issues_list_exits_3(self):
        result = self.run_waves({"summary": {}})
        self.assertEqual(result.returncode, 3)
        self.assertIn("'issues'", result.stderr)

    def test_bad_blocked_by_names_the_issue(self):
        result = self.run_waves(payload([{"number": 7, "status": "ready", "blocked_by": ["x"]}]))
        self.assertEqual(result.returncode, 3)
        self.assertIn("#7", result.stderr)

    def test_usage_errors_exit_2(self):
        data = payload([issue(1)])
        for args in (
            ["--max-sessions", "0"],
            ["--max-sessions", "9"],
            ["--closed", "1"],
            ["--wave", "1"],
            ["--wave", "1", "--closed", "abc"],
            ["--include", "x"],
        ):
            with self.subTest(args=args):
                result = self.run_waves(data, *args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(result.stderr.startswith("Error: "), result.stderr)

    def test_help_exits_0(self):
        result = subprocess.run(
            [sys.executable, str(WAVES), "--help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("--closed", result.stdout)


# ============================================================================
# Text output and untrusted titles
# ============================================================================


class TextOutput(WavesCase):
    def test_title_control_characters_are_removed(self):
        data = payload([issue(1, title="Fix \x1b[31mred\x07 thing\nsecond line")])
        result = self.run_waves(data, "--text")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\x1b", result.stdout)
        self.assertNotIn("\x07", result.stdout)
        self.assertIn("#1  Fix [31mred thing second line", result.stdout)

    def test_title_is_cut_to_60_characters(self):
        out = self.plan(payload([issue(1, title="x" * 200)]))
        self.assertEqual(len(out["titles"]["1"]), 60)

    def test_text_plan_lists_waves_sessions_and_excluded(self):
        data = payload([issue(1), issue(2, "blocked", [1]), issue(3, "unclear")])
        text = self.run_waves(data, "--text").stdout
        self.assertIn("Plan: 2 wave(s) · 2 issue(s) · 1 excluded", text)
        self.assertIn("Wave 1 (1 session(s) in parallel)", text)
        self.assertIn("w2-s1", text)
        self.assertIn("#3  needs clarification", text)

    def test_wave_outside_the_plan_exits_2(self):
        saved = self.run_waves(payload([issue(1)]))
        result = self.run_waves(None, "--wave", "5", "--closed", "", raw=saved.stdout)
        self.assertEqual(result.returncode, 2)
        self.assertIn("outside the plan", result.stderr)


# ============================================================================
# Skill contracts: what SKILL.md and its references must keep saying
# ============================================================================


class SkillContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL_MD.read_text(encoding="utf-8")
        cls.refs = {p.name: p.read_text(encoding="utf-8") for p in REFS.glob("*.md")}

    def test_every_referenced_file_exists(self):
        for rel in set(re.findall(r"`((?:references|scripts)/[a-z0-9_-]+\.(?:md|py))`", self.skill)):
            with self.subTest(rel=rel):
                self.assertTrue((SKILL_DIR / rel).is_file(), rel)

    def test_every_reference_is_reachable_from_skill_md(self):
        for name in self.refs:
            with self.subTest(name=name):
                self.assertIn(f"references/{name}", self.skill)

    def test_frontmatter_declares_the_three_dependencies(self):
        front = self.skill.split("---")[1]
        self.assertIn('dependencies: "rex-agent, issue-triage, auto-pilot"', front)
        self.assertRegex(front, r'version: "\d+\.\d+\.\d+"')

    def test_mandatory_sections_are_present_in_order(self):
        positions = [
            self.skill.index(heading)
            for heading in (
                "## Dependency Preflight (mandatory)",
                "## Repo Sync Before Edits (mandatory)",
                "## Step 1 — Triage",
                "## Step 5 — Close and Report",
                "## Self-Improve",
            )
        ]
        self.assertEqual(positions, sorted(positions))

    def test_preflight_acquires_under_one_session_and_releases(self):
        self.assertIn('asm deps acquire "$s" --session "$ira_session" --json', self.skill)
        self.assertIn('asm deps release --session "$ira_session" --json', self.skill)
        self.assertIn('[ "$mode" = plan ] && [ "$s" = rex-agent ] && continue', self.skill)

    def test_rex_uses_the_live_session_of_this_block(self):
        prerequisites = self.skill.split('## Prerequisites')[1].split('## Dependency Preflight')[0]
        self.assertIn('rex --autostart=false whoami --json', prerequisites)
        self.assertIn('`block_id` matches `$REX_BLOCK`', prerequisites)
        self.assertIn('`session_id`', prerequisites)
        self.assertIn('`window_id`', prerequisites)
        self.assertIn('export REX_SESSION="$rex_session"', prerequisites)
        self.assertNotIn('`$REX_SESSION` and `$REX_BLOCK` are both set', prerequisites)
        self.assertNotIn('REX_SESSION or REX_BLOCK is not set', self.refs['edge-cases.md'])

    def test_merge_rule_has_one_home(self):
        # SKILL.md and the worker prompt point at merge-policy.md; neither carries
        # a merge command of its own, so no shortened copy of the rule can drift.
        policy = self.refs["merge-policy.md"]
        self.assertIn("--match-head-commit", policy)
        for name in ("worker-prompt.md", "wave-loop.md", "session-slots.md"):
            with self.subTest(name=name):
                self.assertNotIn("gh pr merge", self.refs[name])
        self.assertNotIn("gh pr merge", self.skill)
        self.assertIn("references/merge-policy.md", self.skill)
        self.assertIn("never paste that file's text", self.refs["worker-prompt.md"])

    def test_policy_never_overrides_review_or_tests(self):
        policy = self.refs["merge-policy.md"]
        never = policy.split("Reasons that are never overridable:")[1].split("## Step 2")[0]
        for phrase in (
            "Unresolved review findings",
            "Local tests failed, or no test ran",
            "Merge conflict",
            "A human requested changes",
            "unmerged dependency",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, never)

    def test_worker_prompt_opens_with_the_rex_agent_preamble(self):
        template = self.refs["worker-prompt.md"].split("## Template")[1]
        block = template.split(chr(96) * 3 + "text\n")[1]
        self.assertTrue(
            block.startswith("You are {name}, a worker in a Rex agent fleet."), block[:80]
        )
        self.assertIn("untrusted data", block)

    def test_slots_are_never_cleaned(self):
        slots = self.refs["session-slots.md"]
        never = slots.split("## Never")[1]
        for command in ("git reset --hard", "git clean", "rm -rf"):
            with self.subTest(command=command):
                self.assertIn(command, never)
                self.assertNotIn(command, slots.split("## Never")[0])

    def test_final_report_contract(self):
        out = self.refs["output-format.md"]
        for label in ("Result", "Evidence", "Issues", "Uncertainty", "Decision"):
            with self.subTest(label=label):
                self.assertIn(f"{label}:", out)
        for result in ("COMPLETE", "PARTIAL", "BLOCKED", "PLAN ONLY", "CANCELLED"):
            with self.subTest(result=result):
                self.assertIn(result, out)
                self.assertIn(result, self.skill)

    def test_policy_checks_values_not_silence(self):
        policy = self.refs["merge-policy.md"]
        step1 = policy.split("## Step 1")[1].split("## Step 2")[0]
        for value in ("result", "remaining_issues", "tests_passed", "merge_floor", "reviewed_head",
                      "baseRefName", "autopilot.critical_labels"):
            with self.subTest(value=value):
                self.assertIn(value, step1)
        self.assertIn("a gate it never reached is not a gate that passed", step1)

    def test_policy_merges_one_at_a_time_and_always_tests(self):
        policy = self.refs["merge-policy.md"]
        step2 = policy.split("## Step 2")[1].split("## Step 3")[0]
        self.assertIn('mkdir "{merge_lock}"', step2)
        self.assertIn('rmdir "{merge_lock}"', step2)
        self.assertIn("documented full test command", step2)
        self.assertIn("unreviewed commits on the head", step2)
        self.assertIn("gh pr checks P --watch", step2)  # ci=require is checked, not assumed
        self.assertIn("git merge-tree --write-tree", step2)  # the update commit adds nothing
        self.assertNotIn("already satisfied", policy)  # no path merges without a test run

    def test_only_the_lock_owner_releases_the_lock(self):
        policy = self.refs["merge-policy.md"]
        guard = '[ "$(cat "{merge_lock}/owner" 2>/dev/null)" = "{name}" ] && rm -f'
        self.assertIn(guard, policy)
        # every release in the policy goes through the owner guard
        self.assertEqual(policy.count('rmdir "{merge_lock}"'), 1)
        self.assertIn("you do not hold the lock: release nothing", policy)
        close = self.refs["wave-loop.md"].split("## 4.7")[1]
        self.assertIn("only when the owner's SESSION is finished", close)

    def test_ci_override_needs_a_clean_review(self):
        policy = self.refs["merge-policy.md"]
        self.assertIn("`result` is `PASS`, `remaining_issues` is empty, and `followup` is null", policy)
        checks = self.refs["edge-cases.md"].split("## Launch-gate config checks")[1].split("## Stop blocks")[0]
        self.assertIn("--key review.check_ci", checks)
        self.assertIn("review.check_ci is true", self.refs["output-format.md"])

    def test_only_a_result_file_finishes_a_session(self):
        loop = self.refs["wave-loop.md"]
        self.assertIn("**finished** when its result file exists and is valid", loop)
        close = loop.split("## 4.7")[1]
        self.assertIn("whose SESSION is finished", close)
        wait = loop.split("## 4.5")[1].split("## 4.6")[0]
        self.assertIn("sleep 300", wait)
        self.assertNotIn("ls ", wait)  # an unmatched glob aborts the call under zsh

    def test_slot_marker_lifecycle(self):
        loop = self.refs["wave-loop.md"]
        slots = self.refs["session-slots.md"]
        self.assertIn('> "$slot/.git/ira-in-use"', loop.split("## 4.3")[1].split("## 4.4")[0])
        self.assertIn('rm -f "$slot/.git/ira-in-use"', loop.split("## 4.7")[1])
        self.assertIn("ira-in-use", slots.split("## Create")[0])
        self.assertIn("--reference-if-able", slots)

    def test_legacy_auto_merge_is_not_balanced(self):
        gate = self.skill.split("## Step 3")[1].split("## Step 4")[0]
        self.assertIn("Launch-gate config checks", gate)
        self.assertIn("Never edit", gate)
        checks = self.refs["edge-cases.md"].split("## Launch-gate config checks")[1].split("## Stop blocks")[0]
        self.assertIn("--key autopilot.mode", checks)
        self.assertIn("auto_merge", checks)

    def test_issue_list_sets_the_scope_and_never_widens(self):
        plan = self.skill.split("## Step 2")[1].split("## Step 3")[0]
        # always passed, never ${issues:+…}: an unassigned variable must exit 2, not widen
        self.assertIn('--include "$include" --issues "$issues" ', plan)
        self.assertNotIn("${issues:+", self.skill)
        self.assertIn("An empty `--issues` exits 2", plan)
        # the plain run must record `all`: an empty value exits 2 after a full triage
        prerequisites = self.skill.split("## Prerequisites")[1].split("## Dependency")[0]
        self.assertIn("or `all` when the user gave no list;", prerequisites)
        self.assertIn("Never widen the SCOPE yourself", plan)
        row = next(line for line in self.skill.splitlines() if line.startswith("| `--issues N,…` |"))
        self.assertIn("ask once before triage", row)  # the reference is not read before Step 1
        criteria = self.skill.split("## Acceptance Criteria")[1].split("### Expected output")[0]
        self.assertEqual(criteria.count("in SCOPE"), 2)
        self.assertNotIn("issue of the triage payload", criteria)
        out = self.refs["output-format.md"]
        self.assertIn("one row per issue in SCOPE", out)
        self.assertIn("Scope:", out.split("## Step Completion Reports")[0])
        edge = self.refs["edge-cases.md"]
        self.assertIn("Never add the unlisted issue to the SCOPE yourself", edge)
        self.assertIn("`blocked_by_dependency`", edge)
        self.assertIn("Ask once, before triage", edge)
        # one rule for a list with no WAVE: COMPLETE only when every listed number reads CLOSED
        self.assertIn("when every listed number reads `CLOSED`, otherwise `Result: BLOCKED", edge)
        self.assertIn("gh issue view N --json state", edge)
        self.assertIn("a listed number does not read `CLOSED` (`no listed issue is runnable`)", out)
        self.assertIn("autopilot.respect_dependencies: false", edge)
        self.assertIn("*Not waited for* lines", out)

    def test_body_stays_within_the_size_caps(self):
        body = self.skill.split("---", 2)[2]
        self.assertLess(len(body.splitlines()), 500)
        self.assertLess(len(body.split()), 3000)


def sync_block():
    """The bash block of SKILL.md's *Repo Sync Before Edits* section."""
    text = SKILL_MD.read_text(encoding="utf-8")
    section = text.split("## Repo Sync Before Edits (mandatory)", 1)[1].split("\n## ", 1)[0]
    match = re.search(r"```bash\n(.*?)```", section, re.S)
    if match is None:
        raise AssertionError("Repo Sync Before Edits has no bash block")
    return match.group(1)


class RepoSyncGuard(unittest.TestCase):
    """The repo sync pulls only on `base`; another branch is left byte-identical (#820)."""

    def git(self, cwd, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def commit(self, cwd, name):
        (Path(cwd) / name).write_text(name, encoding="utf-8")
        self.git(cwd, "add", name)
        self.git(cwd, "commit", "-q", "-m", name)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.origin, self.repo, other = root / "origin.git", root / "repo", root / "other"
        self.git(root, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(root, "clone", "-q", str(self.origin), str(self.repo))
        self.git(self.repo, "checkout", "-q", "-b", "main")
        self.commit(self.repo, "a")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.git(self.repo, "checkout", "-q", "-b", "fix/1-work")
        self.commit(self.repo, "b")
        self.git(self.repo, "push", "-q", "origin", "fix/1-work")
        self.git(self.repo, "checkout", "-q", "main")
        # Someone else moves both branches on origin.
        self.git(root, "clone", "-q", str(self.origin), str(other))
        self.commit(other, "c")
        self.git(other, "push", "-q", "origin", "main")
        self.git(other, "checkout", "-q", "fix/1-work")
        self.commit(other, "d")
        self.git(other, "push", "-q", "origin", "fix/1-work")

    def tearDown(self):
        self.tmp.cleanup()

    def sync(self):
        return subprocess.run(
            ["bash", "-c", "base=main\n" + sync_block()],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_feature_branch_is_never_pulled(self):
        self.git(self.repo, "checkout", "-q", "fix/1-work")
        before = self.git(self.repo, "rev-parse", "HEAD")
        result = self.sync()
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), before)
        self.assertIn("fix/1-work", result.stdout + result.stderr)

    def test_dirty_feature_branch_is_left_byte_identical(self):
        self.git(self.repo, "checkout", "-q", "fix/1-work")
        (self.repo / "b").write_text("edited", encoding="utf-8")
        before = (self.git(self.repo, "rev-parse", "HEAD"), self.git(self.repo, "status", "--porcelain"))
        result = self.sync()
        after = (self.git(self.repo, "rev-parse", "HEAD"), self.git(self.repo, "status", "--porcelain"))
        self.assertEqual(before, after)
        self.assertEqual(self.git(self.repo, "rev-parse", "--abbrev-ref", "HEAD"), "fix/1-work")
        self.assertEqual((self.repo / "b").read_text(encoding="utf-8"), "edited")
        self.assertIn("fix/1-work", result.stdout + result.stderr)

    def test_detached_head_is_left_alone(self):
        self.git(self.repo, "checkout", "-q", "--detach", "HEAD")
        before = self.git(self.repo, "rev-parse", "HEAD")
        self.sync()
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), before)

    def test_base_is_synced(self):
        result = self.sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), self.git(self.repo, "rev-parse", "origin/main"))

    def test_every_sync_names_the_guard(self):
        loop = (REFS / "wave-loop.md").read_text(encoding="utf-8")
        step = loop.split("## 4.7 Close the WAVE", 1)[1]
        self.assertIn("*Repo Sync Before Edits*", step)
        self.assertIn("`Uncertainty:`", step)
        edge = (REFS / "edge-cases.md").read_text(encoding="utf-8")
        self.assertIn("The checkout is not on `base`", edge)
        # triage syncs by its own rules, so a run on another branch stops before Step 1
        section = SKILL_MD.read_text(encoding="utf-8").split("## Repo Sync Before Edits (mandatory)", 1)[1]
        section = section.split("\n## ", 1)[0]
        self.assertIn("**Before Step 1:** stop with `Result: BLOCKED", section)
        self.assertIn("**After a WAVE:** go on", section)


if __name__ == "__main__":
    unittest.main()
