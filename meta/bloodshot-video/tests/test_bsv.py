"""Tests for skills/bloodshot-video/scripts/bsv.py (stdlib unittest; run from meta/bloodshot-video:
python3 -m unittest discover -s tests -p 'test_*.py'). No network, engine or renderer is needed."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SKILL = ROOT / "skills" / "bloodshot-video"
sys.path.insert(0, str(SKILL / "scripts"))
import bsv  # noqa: E402


def film(**kw):
    base = {
        "film": "demo_film",
        "width": 1920,
        "height": 1080,
        "fps": 60,
        "duration_ms": 8000,
        "sources": ["film.blood", "kit3d.blood"],
        "shots": [
            {"name": "card", "at_ms": 0, "kind": "3d"},
            {"name": "flat", "at_ms": 1760, "kind": "flat"},
            {"name": "hero", "at_ms": 3000, "kind": "3d"},
        ],
        "cues": [{"name": "hit", "at_ms": 4500}],
    }
    return {**base, **kw}


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = bsv.main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


class Scratch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()


class RangeTests(unittest.TestCase):
    def test_a_cut_between_frames_starts_on_the_next_frame(self):
        self.assertEqual(bsv.frame_at(16760, 60), 1006)
        self.assertEqual(bsv.frame_at(3000, 60), 180)

    def test_shots_cover_the_film_without_gap_or_overlap(self):
        got = bsv.ranges(film())
        self.assertEqual([(r["start"], r["end"]) for r in got], [(0, 106), (106, 180), (180, 480)])
        self.assertEqual([r["kind"] for r in got], ["3d", "flat", "3d"])

    def test_a_shot_shorter_than_a_frame_is_refused(self):
        shots = [{"name": "a", "at_ms": 0, "kind": "3d"}, {"name": "b", "at_ms": 1, "kind": "3d"}, {"name": "c", "at_ms": 2, "kind": "3d"}]
        with self.assertRaises(bsv.Fail):
            bsv.ranges(film(shots=shots))

    def test_picks_hold_both_sides_of_each_cut_and_stay_in_the_film(self):
        got = bsv.picks(film(cues=[{"name": "late", "at_ms": 7990}]))
        for f in (0, 105, 106, 179, 180, 479):
            self.assertIn(f, got)
        self.assertLess(max(got), 480)


class FilmJsonTests(unittest.TestCase):
    def bad(self, **kw):
        with self.assertRaises(ValueError) as caught:
            bsv.check_film(film(**kw))
        return str(caught.exception)

    def test_good(self):
        bsv.check_film(film())

    def test_each_mistake_is_named(self):
        shot = {"name": "x", "at_ms": 0, "kind": "3d"}
        self.assertIn("must be 3-40", self.bad(film="Bad-Name"))
        self.assertIn("at_ms 0", self.bad(shots=[{**shot, "at_ms": 5}]))
        self.assertIn("in order", self.bad(shots=[shot, {**shot, "at_ms": 0}]))
        self.assertIn("duration_ms", self.bad(shots=[shot, {**shot, "at_ms": 8000}]))
        self.assertIn("kind", self.bad(shots=[{**shot, "kind": "2d"}]))
        self.assertIn("outside", self.bad(cues=[{"name": "x", "at_ms": 9000}]))
        self.assertIn("fps", self.bad(fps=0))
        self.assertIn("fps", self.bad(fps=True))
        self.assertIn("sources", self.bad(sources=[]))
        self.assertIn("sources", self.bad(sources=["../x.blood"]))
        self.assertIn("name", self.bad(shots=[{"at_ms": 0, "kind": "3d"}]))
        self.assertIn("name", self.bad(cues=[{"name": "a:b", "at_ms": 0}]))


class NewTests(Scratch):
    def test_every_template_and_format_is_complete(self):
        for template in ("card", "liquid"):
            for fmt in ("landscape", "vertical"):
                with self.subTest(template=template, format=fmt):
                    root = self.dir / f"{template}-{fmt}"
                    code, _, err = call("new", root, "--name", "demo_film", "--template", template, "--format", fmt)
                    self.assertEqual((code, err), (0, ""))
                    _, made = bsv.load(str(root))
                    text = bsv.join_sources(root, made)
                    self.assertNotIn("@FILM@", text)
                    self.assertEqual(text.count("\nnamespace "), 1)
                    self.assertEqual(text.count("layout:begin"), 1)
                    self.assertIn(f"W_PX: u32 = {made['width']}", text)
                    self.assertIn(f"H_PX: u32 = {made['height']}", text)
                    self.assertTrue((root / "assets" / "card.png").is_file())
                    self.assertEqual(made["engine_commit"], bsv.COMMIT)
                    for shot in made["shots"][1:]:
                        self.assertRegex(text, rf"T_\w+: u64 = {shot['at_ms']}\n")
                    self.assertRegex(text, rf"T_STOP: u64 = {made['duration_ms']}\n")

    def test_never_overwrites_a_project_and_refuses_a_bad_name(self):
        self.assertEqual(call("new", self.dir / "a", "--name", "demo_film")[0], 0)
        code, _, err = call("new", self.dir / "a", "--name", "demo_film")
        self.assertEqual(code, 1)
        self.assertIn("fix:", err)
        self.assertEqual(call("new", self.dir / "b", "--name", "Bad Name")[0], 1)
        self.assertFalse((self.dir / "b").exists())

    def test_never_overwrites_a_captured_picture(self):
        shot = self.dir / "a" / "assets" / "card.png"
        shot.parent.mkdir(parents=True)
        shot.write_bytes(b"mine")
        code, _, err = call("new", self.dir / "a", "--name", "demo_film")
        self.assertEqual(code, 1)
        self.assertIn("assets/card.png", err)
        self.assertEqual(shot.read_bytes(), b"mine")
        self.assertFalse((self.dir / "a" / "film.json").exists())


class SyncTests(Scratch):
    def setUp(self):
        super().setUp()
        call("new", self.dir / "p", "--name", "demo_film")
        self.root, self.film = bsv.load(str(self.dir / "p"))
        self.home = self.dir / "engine"
        (self.home / "src" / "examples" / "flagship").mkdir(parents=True)
        self.target = self.home / "src" / "examples" / "flagship" / "demo_film.blood"

    def test_writes_the_film_and_mirrors_assets(self):
        bsv.sync(self.root, self.film, self.home)
        store = self.home / "target" / "demo_film_assets"
        self.assertTrue((store / "card.png").is_file())
        (self.root / "assets" / "card.png").rename(self.root / "assets" / "other.png")
        bsv.sync(self.root, self.film, self.home)
        self.assertEqual([p.name for p in store.iterdir()], ["other.png"])

    def test_an_unchanged_film_keeps_its_time_so_it_is_not_rebuilt(self):
        bsv.sync(self.root, self.film, self.home)
        os.utime(self.target, (1, 1))
        bsv.sync(self.root, self.film, self.home)
        self.assertEqual(self.target.stat().st_mtime, 1)

    def test_never_replaces_a_film_it_does_not_own(self):
        self.target.write_text("namespace bloodshot.demo_film\n")
        with self.assertRaises(bsv.Fail):
            bsv.sync(self.root, self.film, self.home)
        self.assertEqual(self.target.read_text(), "namespace bloodshot.demo_film\n")

    def test_a_moved_project_keeps_its_film_but_two_projects_cannot_share_one(self):
        bsv.sync(self.root, self.film, self.home)
        moved = self.dir / "moved"
        self.root.rename(moved)
        bsv.sync(moved, self.film, self.home)
        call("new", self.dir / "p", "--name", "demo_film")
        with self.assertRaises(bsv.Fail):
            bsv.sync(self.root, self.film, self.home)

    def test_clean_removes_only_this_films_copies(self):
        self.addCleanup(lambda: [handle.close() for handle in bsv.HELD] and bsv.HELD.clear())
        bsv.sync(self.root, self.film, self.home)
        other = self.home / "target" / "other.wav"
        other.write_text("keep")
        (self.home / "target" / "demo_film.wav").write_text("x")
        with mock.patch.object(bsv, "need_engine", return_value=self.home):
            self.assertEqual(call("clean", self.root)[0], 0)
            self.assertEqual([p.name for p in (self.home / "target").iterdir()], ["other.wav"])
            self.assertFalse(self.target.exists())
            self.assertTrue((self.root / "film.blood").is_file())
            self.assertEqual(call("clean", self.root)[0], 1)

    def test_the_render_key_follows_sources_assets_settings_and_quality(self):
        def key(film=self.film, draft=False, commit="a"):
            with mock.patch.object(bsv, "engine_commit", return_value=commit):
                return bsv.film_key(self.root, film, draft, self.home)

        first = key()
        self.assertEqual(first, key())
        self.assertNotEqual(first, key(draft=True))
        self.assertNotEqual(first, key(commit="b"))
        self.assertNotEqual(first, key({**self.film, "env": {"BLOODSHOT_SPP": 4}}))
        flat = [{**shot, "kind": "flat"} for shot in self.film["shots"]]
        self.assertNotEqual(first, key({**self.film, "shots": flat}))
        (self.root / "assets" / "card.png").write_bytes(b"x")
        changed = key()
        self.assertNotEqual(first, changed)
        with (self.root / "film.blood").open("a") as fh:
            fh.write("// edit\n")
        self.assertNotEqual(changed, key())

    def test_two_commands_cannot_use_one_film(self):
        self.addCleanup(lambda: [handle.close() for handle in bsv.HELD] and bsv.HELD.clear())
        bsv.hold(self.film, self.home)
        with self.assertRaises(bsv.Fail) as caught:
            bsv.hold(self.film, self.home)
        self.assertIn("wait", caught.exception.fix)
        bsv.hold({**self.film, "film": "other_film"}, self.home)

    def test_a_child_that_outlives_bsv_keeps_the_lock(self):
        bsv.hold(self.film, self.home)
        locks = tuple(handle.fileno() for handle in bsv.HELD)
        child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE, pass_fds=locks)
        for handle in bsv.HELD:
            handle.close()
        bsv.HELD.clear()
        self.addCleanup(lambda: [handle.close() for handle in bsv.HELD] and bsv.HELD.clear())
        with self.assertRaises(bsv.Fail):
            bsv.hold(self.film, self.home)
        child.communicate(b"\n")
        bsv.hold(self.film, self.home)


class GateTests(Scratch):
    def ready(self, **kw):
        return {"problems": [], "engine_state": "missing", "engine": "x", **kw}

    def test_setup_downloads_nothing_without_a_yes(self):
        env = {"BLOODSHOT_HOME": str(self.dir / "engine")}
        with mock.patch.dict(os.environ, env), mock.patch.object(bsv, "preflight_report", return_value=self.ready()):
            with mock.patch.object(bsv, "run") as run:
                code, _, err = call("setup")
        self.assertEqual(code, 3)
        self.assertIn("prebuilt compiler", err)
        run.assert_not_called()
        self.assertFalse((self.dir / "engine").exists())

    def test_setup_never_touches_another_commit(self):
        with mock.patch.object(bsv, "preflight_report", return_value=self.ready(engine_state="other abc")):
            with mock.patch.object(bsv, "run") as run:
                self.assertEqual(call("setup", "--yes")[0], 1)
        run.assert_not_called()

    def test_setup_never_takes_over_a_folder_it_did_not_make(self):
        home = self.dir / "mine"
        (home / ".git").mkdir(parents=True)
        (home / "work.txt").write_text("keep")
        env = {"BLOODSHOT_HOME": str(home)}
        with mock.patch.dict(os.environ, env), mock.patch.object(bsv, "preflight_report", return_value=self.ready()):
            with mock.patch.object(bsv, "run") as run:
                code, _, err = call("setup", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("not made by bsv setup", err)
        run.assert_not_called()

    def test_an_engine_is_ready_only_after_its_sample_passed(self):
        (self.dir / "scripts").mkdir()
        (self.dir / "scripts" / "bloodshot").touch()
        (self.dir / "target").mkdir()
        with mock.patch.object(bsv, "engine_commit", return_value=bsv.COMMIT):
            self.assertEqual(bsv.engine_state(self.dir), "incomplete")
            (self.dir / "target" / "bsv-ready").touch()
            self.assertEqual(bsv.engine_state(self.dir), "ready")
        with mock.patch.object(bsv, "engine_commit", return_value="f" * 40):
            self.assertEqual(bsv.engine_state(self.dir), "other " + "f" * 12)

    def test_stills_explains_a_bad_frame_list(self):
        call("new", self.dir / "p", "--name", "demo_film")
        with mock.patch.object(bsv, "need_engine", return_value=self.dir), mock.patch.object(bsv, "build") as build:
            for at in ("1.5s", "480", "f1,x"):
                code, _, err = call("stills", self.dir / "p", "--at", at)
                self.assertEqual(code, 1)
                self.assertIn("0 to 479", err)
        build.assert_not_called()

    def test_final_render_refuses_placeholder_text(self):
        call("new", self.dir / "p", "--name", "demo_film")
        with mock.patch.object(bsv, "need_engine", return_value=self.dir), mock.patch.object(bsv, "verify") as verify:
            code, _, err = call("render", self.dir / "p")
        self.assertEqual(code, 1)
        self.assertIn("TODO hook line", err)
        self.assertIn("placeholder picture", err)
        verify.assert_not_called()

    def test_a_missing_engine_and_project_say_how_to_go_on(self):
        with mock.patch.dict(os.environ, {"BLOODSHOT_HOME": str(self.dir / "none")}):
            call("new", self.dir / "p", "--name", "demo_film")
            self.assertIn("bsv.py setup", call("verify", self.dir / "p")[2])
        self.assertIn("bsv.py new", call("verify", self.dir / "empty")[2])

    def test_broken_film_json_is_reported_not_raised(self):
        for text in ("{", "[]", "{}", json.dumps(film(shots="x"))):
            (self.dir / "film.json").write_text(text)
            code, _, err = call("verify", self.dir)
            self.assertEqual(code, 1, text)
            self.assertIn("fix:", err)


class JudgeTests(unittest.TestCase):
    facts = {"width": 1920, "height": 1080, "fps": 60.0, "frames": 480, "codec": "h264", "audio": "aac", "made_from": "bsv:k"}
    qa = {
        "picture": {"flash_violations": 0, "peak_general_flashes_per_s": 2, "peak_red_flashes_per_s": 0},
        "audio": {"integrated_lufs": -16.5, "checks": {"lufs": True, "hf_floor": False}},
        "cues": [{"name": "hit", "delta_ms": -16.7, "video_luma_delta": 0.05}],
    }

    def rows(self, facts=None, qa=None, draft=False):
        got = bsv.judge(film(), {**self.facts, **(facts or {})}, {**self.qa, **(qa or {})}, draft, "k")
        return {r["check"]: r["ok"] for r in got}

    def test_a_good_file_has_no_failure_and_still_needs_ears(self):
        rows = self.rows()
        self.assertNotIn(False, rows.values())
        self.assertIsNone(rows["listening"])
        self.assertIsNone(rows["audio hf_floor"])

    def test_failures(self):
        self.assertFalse(self.rows({"frames": 479})["frames"])
        self.assertFalse(self.rows({"width": 960, "height": 540})["size"])
        self.assertTrue(self.rows({"width": 960, "height": 540}, draft=True)["size"])
        self.assertFalse(self.rows({"audio": None})["codecs"])
        self.assertFalse(self.rows(qa={"picture": {"flash_violations": 1}})["flash safety"])
        self.assertTrue(self.rows()["cue hit"])
        self.assertFalse(self.rows(qa={"cues": [{"name": "hit", "delta_ms": 130, "video_luma_delta": 0.05}]})["cue hit"])
        self.assertIsNone(self.rows(qa={"cues": [{"name": "hit", "delta_ms": 5, "video_luma_delta": 0.001}]})["cue hit"])
        self.assertIsNone(self.rows(qa={"cues": [{"name": "hit", "delta_ms": None}]})["cue hit"])

    def test_a_stale_file_fails(self):
        self.assertFalse(self.rows({"made_from": "bsv:old"})["up to date"])
        self.assertFalse(self.rows({"made_from": ""})["up to date"])

    def test_a_long_shot_is_sampled_all_the_way_through(self):
        got = bsv.picks(film(shots=[{"name": "one", "at_ms": 0, "kind": "3d"}], cues=[]))
        self.assertEqual(got, [0, 60, 120, 180, 240, 300, 360, 420, 479])

    def test_a_chopped_edge_names_its_end(self):
        audio = {"integrated_lufs": -16, "checks": {"edge_chop": False}, "sof": {"chop": False}, "eof": {"chop": True}}
        got = bsv.judge(film(), self.facts, {**self.qa, "audio": audio}, False, "k")
        self.assertIn("at the end", next(r["detail"] for r in got if r["check"] == "audio edge_chop"))

    def test_missing_measurements_and_real_faults_are_not_hidden(self):
        self.assertFalse(self.rows(qa={"audio": None})["sound"])
        self.assertIsNone(self.rows(qa={"cues": []})["cue hit"])
        self.assertFalse(self.rows(qa={"audio": {"integrated_lufs": -16, "checks": {"clicks": False}}})["audio clicks"])
        dark = {"flash_violations": 0, "black_head_frames": 12, "frozen_spans": []}
        rows = self.rows(qa={"picture": dark})
        self.assertIsNone(rows["picture black_head_frames"])
        self.assertNotIn("picture frozen_spans", rows)

    def test_a_missing_flash_result_is_not_a_pass(self):
        self.assertFalse(self.rows(qa={"picture": None})["flash safety"])


if __name__ == "__main__":
    unittest.main()
