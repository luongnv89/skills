"""Tests for skills/marketing-video/scripts/mvideo.py (stdlib unittest; run from meta/marketing-video:
python3 -m unittest discover -s tests -p 'test_*.py'). The render test runs only where ffmpeg and a
Chrome that starts are present, and needs no network (silent voice)."""
import filecmp
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import http.server
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills" / "marketing-video" / "scripts"))
import mvideo  # noqa: E402

_CACHE_HOME = tempfile.mkdtemp(prefix="mvideo-xdg-")
_SAVED_XDG = os.environ.get("XDG_CACHE_HOME")


def setUpModule():
    # find_chrome caches the binary that starts under XDG_CACHE_HOME: keep the tests off the user's real cache
    os.environ["XDG_CACHE_HOME"] = _CACHE_HOME


def tearDownModule():
    if _SAVED_XDG is None:
        os.environ.pop("XDG_CACHE_HOME", None)
    else:
        os.environ["XDG_CACHE_HOME"] = _SAVED_XDG
    shutil.rmtree(_CACHE_HOME, ignore_errors=True)


def words(*spec):
    return [{"text": t, "start": s, "end": e} for t, s, e in spec]


class CaptionTests(unittest.TestCase):
    def test_breaks_at_sentence_end_and_max_words(self):
        w = words(("Your", 0.1, 0.3), ("agent", 0.4, 0.7), ("has", 0.72, 0.9), ("forty", 0.95, 1.2), ("skills.", 1.25, 1.6),
                  ("Twelve", 1.9, 2.2), ("are", 2.25, 2.4), ("broken.", 2.45, 2.9))
        chunks = [c["text"] for c in mvideo.chunk_captions(w)]
        self.assertEqual(chunks, ["Your agent has", "forty skills.", "Twelve are broken."])

    def test_breaks_at_long_pause_and_char_limit(self):
        w = words(("Supercalifragilistic", 0.0, 0.8), ("word", 0.9, 1.1), ("after", 2.0, 2.2), ("pause", 2.25, 2.5))
        chunks = [c["text"] for c in mvideo.chunk_captions(w)]
        self.assertEqual(chunks, ["Supercalifragilistic", "word", "after pause"])

    def test_chunk_holds_until_next_one(self):
        w = words(("one.", 0.0, 0.4), ("two.", 0.7, 1.0))
        c = mvideo.chunk_captions(w)
        self.assertEqual(c[0]["end"], 0.7)
        self.assertEqual(c[1]["end"], 1.0)

    def test_attach_punctuation_from_script(self):
        w = words(("skills", 0, 1), ("Twelve", 1, 2), ("its", 2, 3), ("free", 3, 4))
        out = mvideo.attach_punctuation("forty skills. Twelve, it's free!", w)
        self.assertEqual([x["text"] for x in out], ["skills.", "Twelve,", "it's", "free!"])

    def test_attach_punctuation_keeps_unmatched_word(self):
        w = words(("ASM", 0, 1))
        self.assertEqual(mvideo.attach_punctuation("A S M rocks", w)[0]["text"], "ASM")


class TimelineTests(unittest.TestCase):
    def test_durations_offsets_and_frames(self):
        board = {"scenes": [{"id": "a", "min": 1.0}, {"id": "b", "min": 0.5, "pad": 0.2}, {"id": "c", "min": 2.0}]}
        speech = {"b": {"duration": 1.234, "words": words(("hi", 0.1, 0.4))}}
        tl = mvideo.build_timeline(board, speech)
        self.assertEqual([s["start"] for s in tl["scenes"]], [0.0, 1.0, 2.4333])  # b: 1.434 s -> 43 frames
        self.assertEqual(tl["frames"], 30 + 43 + 60)
        self.assertEqual(tl["duration"], round(133 / 30, 4))
        self.assertEqual(tl["words"][0]["start"], 1.1)

    def test_many_scenes_stay_on_the_frame_grid(self):
        board = {"scenes": [{"id": f"s{i}", "min": 1.0} for i in range(40)]}
        speech = {f"s{i}": {"duration": 0.8 + i / 997, "words": []} for i in range(40)}
        tl = mvideo.build_timeline(board, speech)
        self.assertEqual(tl["frames"], sum(round((s["end"] - s["start"]) * 30) for s in tl["scenes"]))
        self.assertEqual(round(tl["scenes"][-1]["end"] * 30), tl["frames"])

    def test_words_stay_inside_their_scene_on_one_grid(self):
        # speech lengths off the frame grid, with and without pad: every scene's first word starts at or after the
        # scene and its last word ends at or before it, and every time has the same 4 decimals (#769)
        durs = (1.2345, 0.0333, 2.71828, 0.5, 1.001, 3.14159, 0.0167, 1.9999)
        for fps in (24, 25, 30, 60):
            for pad in (0, 0.01, 0.25):
                board = {"scenes": [{"id": f"s{i}", "min": 0.5, "pad": pad} for i in range(len(durs))]}
                speech = {f"s{i}": {"duration": d, "words": words(("one", 0.0, d / 3), ("two", d / 3, d))}
                          for i, d in enumerate(durs)}
                tl = mvideo.build_timeline(board, speech, fps)
                for i, sc in enumerate(tl["scenes"]):
                    first, last = tl["words"][2 * i], tl["words"][2 * i + 1]
                    with self.subTest(fps=fps, pad=pad, scene=sc["id"]):
                        self.assertLessEqual(sc["start"], first["start"])
                        self.assertLessEqual(last["end"], sc["end"])
                        self.assertGreaterEqual(sc["end"] - sc["start"], round(durs[i], 4) - 1e-9)
                        for v in (sc["start"], sc["end"], sc["speech"], first["start"], first["end"], last["end"]):
                            self.assertEqual(v, round(v, 4))
                self.assertEqual(tl["frames"], tl["scenes"][-1]["end_frame"])
        # a word timed past the measured duration still ends inside its scene, which grows to hold it
        tl = mvideo.build_timeline({"scenes": [{"id": "a", "min": 0.5, "pad": 0}]},
                                   {"a": {"duration": 1.2345, "words": words(("x", 0.0, 1.2545))}})
        self.assertEqual((tl["scenes"][0]["end_frame"], tl["words"][0]["end"]), (38, 1.2545))

    def test_onset_threshold_follows_the_floor(self):
        cases = [(None, -60.0), ((float("-inf"), float("-inf")), -60.0), ((-80.0, -75.0), -60.0),
                 ((-45.0, -40.2), -35.0), ((-55.0, -45.0), -42.0), ((-20.0, -10.0), -35.0)]
        for floor, want in cases:
            self.assertEqual(mvideo.onset_threshold(floor), want, floor)


class SheetTimesTests(unittest.TestCase):
    def test_second_tile_is_the_end_of_the_first_scene(self):
        tl = {"scenes": [{"start": 0.0, "end": 3.0}, {"start": 3.0, "end": 5.0}, {"start": 5.0, "end": 9.0}]}
        self.assertEqual(mvideo.sheet_times(tl), [0.0, 2.8, 4.0, 7.0])

    def test_short_first_scene_never_goes_before_its_start(self):
        tl = {"scenes": [{"start": 0.0, "end": 0.1}, {"start": 0.1, "end": 1.1}]}
        times = mvideo.sheet_times(tl)
        self.assertEqual(times[1], 0.0)
        self.assertEqual(len(times), 3)


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def write(self, board):
        (self.d / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")

    def test_rejects_bad_and_duplicate_ids_and_min(self):
        for board, needle in [({"scenes": [{"id": "Hook"}]}, "valid id"), ({"scenes": [{"id": "a"}, {"id": "a"}]}, "twice"),
                              ({"scenes": [{"id": "a", "min": 99}]}, "min must"), ({"scenes": []}, "no scenes"),
                              ({"scenes": [{"id": "a", "vo": 3}]}, "vo must")]:
            self.write(board)
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.load_board(self.d)
            self.assertIn(needle, str(cm.exception))

    def test_invalid_json_and_missing_file(self):
        with self.assertRaises(mvideo.KitError):
            mvideo.load_board(self.d)
        (self.d / "storyboard.json").write_text("{", encoding="utf-8")
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.load_board(self.d)
        self.assertIn("not valid JSON", str(cm.exception))
        (self.d / "storyboard.json").write_bytes(b"\xff\xfe{")
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.load_board(self.d)
        self.assertIn("not valid JSON", str(cm.exception))

    def test_init_keeps_existing_files(self):
        (self.d / "scenes.html").write_text("mine", encoding="utf-8")
        res = mvideo.cmd_init(self.d)
        self.assertEqual(res["created"], ["storyboard.json", ".gitignore"])
        self.assertEqual((self.d / "scenes.html").read_text(encoding="utf-8"), "mine")

    def test_init_writes_a_gitignore_for_the_large_files_and_keeps_one_that_exists(self):
        mvideo.cmd_init(self.d)
        ignored = (self.d / ".gitignore").read_text(encoding="utf-8").split()
        for name in ("audio/", "out/", "work/", "voice.wav"):
            self.assertIn(name, ignored)
        for plan in ("brief.md", "storyboard.json", "scenes.html", "PUBLISH.md", "product-facts.md"):
            self.assertNotIn(plan, ignored)
        other = Path(tempfile.mkdtemp(dir=self.d))
        (other / ".gitignore").write_text("mine\n", encoding="utf-8")
        res = mvideo.cmd_init(other)
        self.assertIn(".gitignore", res["kept"])
        self.assertEqual((other / ".gitignore").read_text(encoding="utf-8"), "mine\n")

    def test_init_writes_a_five_beat_todo_skeleton(self):
        res = mvideo.cmd_init(self.d)
        self.assertEqual(res["created"], ["scenes.html", "storyboard.json", ".gitignore"])
        board = mvideo.load_board(self.d)
        beats = ["before", "break", "climb", "turn", "land"]  # the skill's five beats (SKILL.md Step 3)
        self.assertEqual([s["id"] for s in board["scenes"]], beats)
        self.assertEqual([s["beat"] for s in board["scenes"]], beats)
        self.assertEqual([s["vo"] for s in board["scenes"]], [""] * 5)
        self.assertIn("TODO", board["title"])
        self.assertNotIn("pronounce", board)
        html = (self.d / "scenes.html").read_text(encoding="utf-8")
        template = (mvideo.TEMPLATE / "scenes.html").read_text(encoding="utf-8")
        self.assertNotIn("Acme", html)
        self.assertEqual(re.findall(r'data-scene="([a-z0-9-]+)"', html), beats)  # one section per scene, in order
        for b in beats:
            self.assertIn(f"TODO: scene {b}", html)
        # the template's style and runtime, unchanged: everything outside its <main id="stage"> block
        self.assertTrue(html.startswith(template[:template.index('<main id="stage">')]))
        self.assertTrue(html.endswith(template[template.index("</main>"):]))
        self.assertIn("window.__seek", html)

    def test_init_sections_follow_a_storyboard_written_first(self):
        (self.d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "pager"}, {"id": "one-line"}]}), encoding="utf-8")
        res = mvideo.cmd_init(self.d)
        self.assertEqual(res["kept"], ["storyboard.json"])
        html = (self.d / "scenes.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'data-scene="([a-z0-9-]+)"', html), ["pager", "one-line"])
        other = Path(tempfile.mkdtemp(dir=self.d))
        (other / "storyboard.json").write_text("{", encoding="utf-8")
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.cmd_init(other)
        self.assertIn("not valid JSON", str(cm.exception))
        self.assertFalse((other / "scenes.html").exists())

    def test_init_example_copies_the_acme_sample_byte_for_byte(self):
        with mock.patch.object(sys, "stdout", io.StringIO()):
            self.assertEqual(mvideo.main(["init", str(self.d), "--example"]), 0)
        for name in ("scenes.html", "storyboard.json"):
            self.assertTrue(filecmp.cmp(self.d / name, mvideo.TEMPLATE / name, shallow=False), name)
        self.assertEqual(mvideo.placeholders(mvideo.load_board(self.d), silent=False), [])  # the sample is never refused
        plain = Path(tempfile.mkdtemp(dir=self.d))
        with mock.patch.object(sys, "stdout", io.StringIO()):
            self.assertEqual(mvideo.main(["init", str(plain)]), 0)
        self.assertFalse(filecmp.cmp(plain / "storyboard.json", mvideo.TEMPLATE / "storyboard.json", shallow=False))

    def test_skeleton_needs_the_template_stage(self):
        tpl = Path(tempfile.mkdtemp(dir=self.d))
        (tpl / "scenes.html").write_text("<!doctype html><body><div id=\"stage\"></div></body>", encoding="utf-8")
        with mock.patch.object(mvideo, "TEMPLATE", tpl):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_init(self.d)
        self.assertIn('<main id="stage">', str(cm.exception))
        self.assertIn("--example", cm.exception.fix)

    def test_template_board_matches_template_scenes(self):
        board = json.loads((mvideo.TEMPLATE / "storyboard.json").read_text(encoding="utf-8"))
        html = (mvideo.TEMPLATE / "scenes.html").read_text(encoding="utf-8")
        for s in board["scenes"]:
            self.assertIn(f'data-scene="{s["id"]}"', html)
        self.assertNotRegex(html, r'(src|href)="https?://')


class EvaluateTests(unittest.TestCase):
    def probe(self, **kw):
        p = {"width": 1080, "height": 1920, "vcodec": "h264", "pix_fmt": "yuv420p", "acodec": "aac", "fps": 30.0, "duration": 30.0}
        p.update(kw)
        return p

    def test_clean_vertical(self):
        blockers, warnings, fits = mvideo.evaluate("vertical", self.probe(), -14.2)
        self.assertEqual((blockers, warnings), ([], []))
        self.assertTrue(all(fits.values()))

    def test_blockers(self):
        blockers, _, _ = mvideo.evaluate("vertical", self.probe(width=720, acodec=None, fps=12.0), None)
        self.assertEqual(len(blockers), 3)

    def test_length_caps_warn_per_platform(self):
        _, warnings, fits = mvideo.evaluate("vertical", self.probe(duration=150.0), -14)
        self.assertFalse(fits["Facebook Reels"])
        self.assertTrue(fits["TikTok"])
        self.assertTrue(any("Facebook Reels" in w for w in warnings))
        _, warnings, fits = mvideo.evaluate("x", self.probe(width=720, height=1280, duration=150.0), -14)
        self.assertEqual(fits, {"X": False})

    def test_size_bitrate_and_minimum_length(self):
        blockers, warnings, _ = mvideo.evaluate("vertical", self.probe(bytes=400 * 1024 * 1024, duration=60.0), -14)
        self.assertTrue(any("300 MB" in b for b in blockers))
        self.assertTrue(any("25 Mbps" in b for b in blockers))
        _, warnings, _ = mvideo.evaluate("vertical", self.probe(duration=2.0, bytes=1000), -14)
        self.assertTrue(any("3 s minimum" in w for w in warnings))

    def test_loudness_warning(self):
        _, warnings, _ = mvideo.evaluate("vertical", self.probe(), -24.0)
        self.assertTrue(any("loudness" in w for w in warnings))


@unittest.skipUnless(os.name == "posix", "the fake Chrome binaries are POSIX scripts")
class ChromeDiscoveryTests(unittest.TestCase):
    """find_chrome: --chrome alone; else CHROME first (no cache read); else the cached binary (its mode, then the
    other mode), then the search; a binary that can't load costs one start."""

    def setUp(self):
        self.xdg = os.path.realpath(tempfile.mkdtemp())  # resolved: macOS's TMPDIR sits behind a /var symlink
        self.addCleanup(shutil.rmtree, self.xdg, True)
        env = {k: v for k, v in os.environ.items() if k != "CHROME"}
        env["XDG_CACHE_HOME"] = self.xdg
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)
        self.bins = {}
        for name in ("good", "other", "broken"):
            f = Path(self.xdg) / name
            f.write_text("#!/bin/sh\n")
            f.chmod(0o755)
            self.bins[name] = str(f)

    def starts(self, working, sandbox_off_only=(), crash="No usable sandbox! Update your kernel"):
        calls = []

        def fake(binary, no_sandbox):
            calls.append((binary, no_sandbox))
            if binary in sandbox_off_only:
                return (True, "") if no_sandbox else (False, crash)
            if binary in working:
                return True, ""
            return False, "error while loading shared libraries: libatk-1.0.so.0: cannot open shared object file"
        return calls, fake

    def test_preflight_caches_and_render_reuses_without_searching(self):
        calls, fake = self.starts({self.bins["good"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["broken"], self.bins["good"]]):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], False))
        cache = json.loads(mvideo.chrome_cache_path().read_text())
        self.assertEqual(cache, {"path": self.bins["good"], "no_sandbox": False})
        calls2, fake2 = self.starts({self.bins["good"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake2), \
                mock.patch.object(mvideo, "chrome_candidates", side_effect=AssertionError("must not search")):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], False))
        self.assertEqual(calls2, [(self.bins["good"], False)])  # one start, no search

    def test_stale_cache_falls_back_to_a_fresh_search(self):
        mvideo.write_chrome_cache(self.bins["broken"], False)
        calls, fake = self.starts({self.bins["other"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["other"]]):
            path, _, tried = mvideo.find_chrome()
        self.assertEqual(path, self.bins["other"])
        self.assertIn("no longer starts", tried[0]["error"])
        self.assertEqual(json.loads(mvideo.chrome_cache_path().read_text())["path"], self.bins["other"])
        # a cached path that was deleted is ignored outright
        os.remove(self.bins["other"])
        self.assertIsNone(mvideo.read_chrome_cache())

    def test_explicit_and_env_win_over_the_cache(self):
        mvideo.write_chrome_cache(self.bins["good"], False)
        _, fake = self.starts({self.bins["good"], self.bins["other"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake):
            self.assertEqual(mvideo.find_chrome(self.bins["other"])[0], self.bins["other"])
            self.assertEqual(mvideo.read_chrome_cache()["path"], self.bins["other"])  # a working --chrome is cached
            # a relative --chrome is made absolute before it is started and cached
            cwd = os.getcwd()
            os.chdir(self.xdg)
            self.addCleanup(os.chdir, cwd)
            self.assertEqual(mvideo.find_chrome("./good")[0], self.bins["good"])
            self.assertEqual(mvideo.read_chrome_cache()["path"], self.bins["good"])
            os.environ["CHROME"] = "./good"  # a relative CHROME is made absolute too
            self.assertEqual(mvideo.chrome_candidates()[0], self.bins["good"])
            os.environ["CHROME"] = self.bins["other"]
            mvideo.write_chrome_cache(self.bins["good"], False)
            self.assertEqual(mvideo.find_chrome()[0], self.bins["other"])

    def test_missing_library_is_not_retried_without_the_sandbox(self):
        calls, fake = self.starts(set())
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["broken"]]):
            path, _, tried = mvideo.find_chrome()
        self.assertIsNone(path)
        self.assertEqual(calls, [(self.bins["broken"], False)])
        self.assertIn("libatk", tried[0]["error"])
        self.assertFalse(mvideo.chrome_cache_path().exists())

    def test_sandbox_failure_is_retried_and_its_mode_cached(self):
        calls, fake = self.starts(set(), sandbox_off_only={self.bins["good"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["good"]]):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True))
        self.assertEqual(calls, [(self.bins["good"], False), (self.bins["good"], True)])
        calls2, fake2 = self.starts(set(), sandbox_off_only={self.bins["good"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake2), \
                mock.patch.object(mvideo, "chrome_candidates", side_effect=AssertionError("must not search")):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True))
        self.assertEqual(calls2, [(self.bins["good"], True)])  # the cached mode is used straight away

    def test_bare_crash_dump_is_retried_without_the_sandbox(self):
        # seen on a container host: the sandboxed start dies with only a stack trace, no "sandbox" in it
        calls, fake = self.starts(set(), sandbox_off_only={self.bins["good"]},
                                  crash="trp: 0000000000000000 msk: 0000000000000000 cr2: 0000000000000000 | [end of stack trace]")
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["good"]]):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True))

    def test_harmless_no_such_file_lines_in_chrome_stderr_still_retry(self):
        # the real last 2 stderr lines of the host's working Chromium with crashpad on and the sandbox on
        crashpad = ("[ERROR:third_party/crashpad/crashpad/util/file/file_io_posix.cc:145] open "
                    "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq: No such file or directory (2) | "
                    "[ERROR:file_io_posix.cc:145] open /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq: "
                    "No such file or directory (2)")
        for err in (crashpad, "Failed to connect to socket /run/dbus/system_bus_socket: No such file or directory",
                    "Permission denied (13) opening /dev/shm"):
            calls, fake = self.starts(set(), sandbox_off_only={self.bins["good"]}, crash=err)
            with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                    mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["good"]]):
                self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True), err)
            os.remove(mvideo.chrome_cache_path())

    def test_os_errors_from_starting_the_process_are_not_retried(self):
        for err in ("[Errno 2] No such file or directory: '/gone/chrome'", "[Errno 13] Permission denied: '/x'",
                    "[Errno 8] Exec format error: '/x'"):
            calls = []

            def fake(binary, no_sandbox, err=err):
                calls.append(no_sandbox)
                return False, err
            with mock.patch.object(mvideo, "chrome_starts", side_effect=fake):
                self.assertEqual(mvideo.start_mode(self.bins["broken"]), (None, err))
            self.assertEqual(calls, [False], err)

    def test_failed_cached_binary_is_tried_once_more_in_the_other_mode_only(self):
        mvideo.write_chrome_cache(self.bins["good"], False)
        calls, fake = self.starts(set(), sandbox_off_only={self.bins["good"]}, crash="[end of stack trace]")
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["good"]]):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True))
        self.assertEqual(calls, [(self.bins["good"], False), (self.bins["good"], True)])  # 2 starts, not 3

    def test_cached_binary_outside_the_search_gets_its_other_mode_and_is_recached(self):
        # the CHROME-once promise: a binary no glob lists, cached in the wrong mode, must still be found
        mvideo.write_chrome_cache(self.bins["good"], False)
        calls, fake = self.starts(set(), sandbox_off_only={self.bins["good"]}, crash="[end of stack trace]")
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["broken"]]):
            self.assertEqual(mvideo.find_chrome()[:2], (self.bins["good"], True))
        self.assertEqual(calls, [(self.bins["good"], False), (self.bins["good"], True)])
        self.assertEqual(mvideo.read_chrome_cache(), {"path": self.bins["good"], "no_sandbox": True})

    def test_broken_explicit_chrome_stops_but_broken_env_chrome_searches_on(self):
        _, fake = self.starts({self.bins["good"]})
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "CHROME_CANDIDATES", []), \
                mock.patch.object(mvideo, "HEADLESS_GLOBS", []), mock.patch.object(mvideo, "ABS_GLOBS", []), \
                mock.patch.object(mvideo.shutil, "which", side_effect=lambda c: self.bins["good"] if c == "chromium" else None):
            mvideo.CHROME_CANDIDATES.append("chromium")
            path, _, tried = mvideo.find_chrome(self.bins["broken"])
            self.assertIsNone(path)
            self.assertEqual([t["path"] for t in tried], [self.bins["broken"]])
            # a missing path or an unknown bare name is "not found", never a quiet fall-back to the search
            for gone in ("/nonexistent/chrome", "no-such-chrome-binary"):
                path, _, tried = mvideo.find_chrome(gone)
                self.assertIsNone(path, gone)
                self.assertEqual(tried, [{"path": gone, "error": "not found"}])
            self.assertEqual(mvideo.find_chrome("chromium")[0], self.bins["good"])  # a bare name is looked up on PATH
            os.environ["CHROME"] = self.bins["broken"]
            self.assertEqual(mvideo.find_chrome()[0], self.bins["good"])

    def test_cached_binary_is_not_started_again_by_the_search(self):
        mvideo.write_chrome_cache(self.bins["good"], False)
        calls, fake = self.starts(set())  # it can't load: one start, no other mode, and the search skips it
        with mock.patch.object(mvideo, "chrome_starts", side_effect=fake), \
                mock.patch.object(mvideo, "chrome_candidates", return_value=[self.bins["good"], self.bins["other"]]):
            self.assertIsNone(mvideo.find_chrome()[0])
        self.assertEqual(calls, [(self.bins["good"], False), (self.bins["other"], False)])

    def test_failed_cache_write_leaves_no_temp_file(self):
        with mock.patch.object(mvideo.os, "replace", side_effect=OSError("disk full")):
            mvideo.write_chrome_cache(self.bins["good"], False)  # must not raise
        d = mvideo.chrome_cache_path().parent
        self.assertEqual(list(d.iterdir()), [])

    def test_cache_types_and_trust(self):
        p = mvideo.chrome_cache_path()
        mvideo.write_chrome_cache(self.bins["good"], False)
        self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        p.write_text(json.dumps({"path": self.bins["good"], "no_sandbox": "false"}))
        p.chmod(0o600)
        self.assertEqual(mvideo.read_chrome_cache(), {"path": self.bins["good"], "no_sandbox": False})
        for bad in ([1, 2], {"path": 3}, {"nope": 1}):
            p.write_text(json.dumps(bad))
            self.assertIsNone(mvideo.read_chrome_cache(), bad)
        p.write_text(json.dumps({"path": self.bins["good"], "no_sandbox": False}))
        p.chmod(0o666)  # others could point it at any binary
        self.assertIsNone(mvideo.read_chrome_cache())
        p.chmod(0o620)  # group-writable is just as open
        self.assertIsNone(mvideo.read_chrome_cache())
        p.chmod(0o600)
        self.assertIsNotNone(mvideo.read_chrome_cache())
        with mock.patch.object(mvideo.os, "getuid", return_value=os.getuid() + 1):  # someone else's file
            self.assertIsNone(mvideo.read_chrome_cache())
        real = p.parent / "elsewhere.json"  # a symlink at the cache path is never followed, even to a good file
        p.rename(real)
        p.symlink_to(real)
        self.assertIsNone(mvideo.read_chrome_cache())
        p.unlink()
        os.mkfifo(p, 0o600)  # a FIFO is rejected without hanging the read
        done = []
        t = threading.Thread(target=lambda: done.append(mvideo.read_chrome_cache()), daemon=True)
        t.start()
        t.join(5)
        self.assertEqual(done, [None])
        # a FIFO this user owns, with a writer feeding it valid JSON, is still not a cache (only regular files are)
        keep = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, keep)
        w = os.open(p, os.O_WRONLY)
        os.write(w, json.dumps({"path": self.bins["good"], "no_sandbox": False}).encode())
        os.close(w)
        self.assertIsNone(mvideo.read_chrome_cache())

    def test_cache_write_never_follows_a_planted_symlink(self):
        victim = Path(self.xdg) / "victim.txt"
        victim.write_text("keep me")
        victim.chmod(0o644)
        p = mvideo.chrome_cache_path()
        p.parent.mkdir(parents=True)
        p.symlink_to(victim)
        mvideo.write_chrome_cache(self.bins["good"], False)
        self.assertEqual(victim.read_text(), "keep me")
        self.assertEqual(victim.stat().st_mode & 0o777, 0o644)
        self.assertFalse(p.is_symlink())
        self.assertEqual(mvideo.read_chrome_cache()["path"], self.bins["good"])
        self.assertEqual([f.name for f in p.parent.iterdir()], ["chrome.json"])  # no temp file left

    def test_preflight_reports_the_cache_only_when_it_will_be_used(self):
        with mock.patch.object(mvideo, "find_chrome", return_value=(self.bins["good"], False, [])):
            self.assertIsNone(mvideo.preflight()["tools"]["chrome_cache"])  # nothing cached
            mvideo.write_chrome_cache(self.bins["good"], False)
            self.assertEqual(mvideo.preflight()["tools"]["chrome_cache"], str(mvideo.chrome_cache_path()))
            mvideo.chrome_cache_path().chmod(0o666)  # distrusted: the next command searches again
            self.assertIsNone(mvideo.preflight()["tools"]["chrome_cache"])
            mvideo.write_chrome_cache(self.bins["other"], False)  # trusted, but for another binary
            self.assertIsNone(mvideo.preflight()["tools"]["chrome_cache"])

    def test_portable_chromium_folders_are_searched(self):
        home, root = Path(self.xdg) / "home", Path(self.xdg) / "root"
        found = []
        for rel in (home / ".local/share/acme/chrome-linux64/chrome", home / ".hermes/tools/chromium-1208/chrome-linux64/chrome",
                    root / "opt/vendor/chrome-linux/chrome", root / "opt/chromium-browser/chrome"):
            rel.parent.mkdir(parents=True)
            rel.write_text("#!/bin/sh\n")
            rel.chmod(0o755)
            found.append(str(rel))
        with mock.patch.object(mvideo, "CHROME_CANDIDATES", []):
            got = mvideo.chrome_candidates(home=home, root=root)
        self.assertEqual(sorted(got), sorted(found))

    def test_start_timeout_is_short(self):
        seen = {}

        def fake_run(args, **kw):
            seen["timeout"] = kw["timeout"]
            # Chrome's own TMPDIR is left alone: it builds socket paths under it, and a longer one crashed it
            self.assertNotIn("env", kw)
            raise subprocess.TimeoutExpired(args, kw["timeout"])
        with mock.patch.object(mvideo.subprocess, "run", side_effect=fake_run):
            ok, err = mvideo.chrome_starts(self.bins["broken"], False)
        self.assertFalse(ok)
        self.assertLessEqual(seen["timeout"], 15)

    def test_unwritable_cache_is_not_an_error(self):
        os.environ["XDG_CACHE_HOME"] = "/proc/nonexistent-mvideo"
        mvideo.write_chrome_cache(self.bins["good"], False)  # must not raise
        self.assertIsNone(mvideo.read_chrome_cache())


@unittest.skipUnless(os.name == "posix" and mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg and ffprobe")
class RenderTests(unittest.TestCase):
    """End to end without network: silent voice, render a 1.5 s vertical cut, check it."""

    @classmethod
    def setUpClass(cls):
        cls.chrome = mvideo.find_chrome()[0]
        if not cls.chrome:
            raise unittest.SkipTest("no Chrome/Chromium starts on this machine")

    def test_template_phone_layouts_fit_the_vertical_safe_area(self):
        _, no_sandbox, _ = mvideo.find_chrome()
        b = mvideo.Browser(self.chrome, no_sandbox)
        try:
            b.open((mvideo.TEMPLATE / "scenes.html").as_uri(), 1080, 1920)
            box = b.js("""(() => {
              document.body.dataset.format = 'vertical';
              document.querySelectorAll('section').forEach((s) => s.classList.remove('on'));
              document.getElementById('stage').insertAdjacentHTML('beforeend',
                '<section id="t0" class="on"><div class="phone"><img alt=""></div></section>' +
                '<section id="t1"><div class="kicker">Before</div><div class="mid">A line above the phone.</div>' +
                '<div class="phone"><img alt=""></div></section>' +
                '<section id="t2" class="phone-hero"><div class="copy"><div class="kicker">Pace</div>' +
                '<div class="mid">Know before you hit the limit, every week.</div><div class="small">One short line.</div></div>' +
                '<img class="shotphone" alt="" style="aspect-ratio: 440 / 956"></section>' +
                '<section id="t3" class="phone-hero"><div class="copy"><div class="mid">Wide</div></div>' +
                '<img class="shotphone" alt="" style="aspect-ratio: 1280 / 800"></section>');
              const r = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
              const show = (id) => { document.querySelectorAll('section').forEach((s) => s.classList.toggle('on', s.id === id)); };
              const out = { alone: r(document.querySelector('#t0 .phone')) };
              show('t1');
              out.withText = r(document.querySelector('#t1 .phone'));
              out.kicker = r(document.querySelector('#t1 .kicker'));
              show('t2');
              const copy = document.querySelector('#t2 .copy');
              out.copy = r(copy);
              out.textBottom = Math.max(...[...copy.children].map((e) => e.getBoundingClientRect().bottom));
              out.hero = r(document.querySelector('#t2 .shotphone'));
              show('t3');
              out.wide = r(document.querySelector('#t3 .shotphone'));
              out.wideFit = getComputedStyle(document.querySelector('#t3 .shotphone')).objectFit;
              return out;
            })()""")
        finally:
            b.close()
        # the default phone fits the safe area at its 9:19.5 shape (a phone squeezed by the flex column would
        # still "fit"): 270 top, 680 bottom band + 150 caption room, 120 left, 300 right; alone and under text
        for key in ("alone", "withText"):
            left, top, right, bottom = box[key]
            self.assertGreaterEqual(top, 270, key)
            self.assertLessEqual(bottom, 1920 - 830, key)
            self.assertGreaterEqual(left, 120, key)
            self.assertLessEqual(right, 1080 - 300, key)
            self.assertAlmostEqual((bottom - top) / (right - left), 19.5 / 9, delta=0.03, msg=key)
        self.assertGreaterEqual(box["kicker"][1], 270)  # text sharing the scene stays out of the top zone
        cl, ct, cr, cb = box["copy"]
        hl, ht, hr, hb = box["hero"]
        # phone-hero: text inside the top of the safe area (120 px right margin above y = 840), its last line
        # ending above the phone (a caption over budget wraps down behind it), phone below the text box, clear of
        # the right-side buttons, and big enough to read (wider than half the frame's safe width)
        self.assertGreaterEqual(ct, 270)
        self.assertGreaterEqual(cl, 120)
        self.assertLessEqual(cr, 960)
        self.assertLessEqual(box["textBottom"], ht)
        self.assertLessEqual(cb, ht)
        self.assertLessEqual(hr, 780)
        self.assertGreater(hr - hl, 500)
        self.assertLessEqual(hb, 1920)
        # a landscape image put in phone-hero by mistake is capped, never off-frame or under the right buttons
        self.assertLessEqual(box["wide"][2], 780)
        # and letterboxed inside its capped box, never stretched (the box alone can't show distortion)
        self.assertEqual(box["wideFit"], "contain")

    def test_silent_render_and_check(self):
        d = Path(tempfile.mkdtemp())
        try:
            mvideo.cmd_init(d)
            (d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "hook", "min": 0.8}, {"id": "land", "min": 0.7}]}),
                                               encoding="utf-8")
            (d / "scenes.html").write_text((mvideo.TEMPLATE / "scenes.html").read_text(encoding="utf-8"), encoding="utf-8")
            board = json.loads((d / "storyboard.json").read_text(encoding="utf-8"))
            self.assertEqual(len(board["scenes"]), 2)
            res = mvideo.cmd_voice(d, None, None, silent=True)
            self.assertEqual(res["captions"], 0)
            out = mvideo.cmd_render(d, "vertical", None, None)
            self.assertEqual(out["outputs"][0]["frames"], 45)
            report, code = mvideo.cmd_check(d)
            self.assertEqual(code, 0, report)
            f = report["files"][0]
            self.assertEqual((f["width"], f["height"], f["vcodec"], f["acodec"]), (1080, 1920, "h264", "aac"))
            self.assertTrue(Path(f["sheet"]).exists())
            # 3 tiles (frame 0, the end of hook, the middle of land) in one row of the shared 360 px tiling
            self.assertEqual(self._size(Path(f["sheet"])), (3 * 360 + 2 * 6, 640))
            x = mvideo.cmd_x(d)
            self.assertEqual([o["format"] for o in x["outputs"]], ["x"])
            report, code = mvideo.cmd_check(d)
            self.assertEqual(code, 0, report)
            self.assertEqual({(r["format"], r["width"], r["height"]) for r in report["files"]},
                             {("vertical", 1080, 1920), ("x", 720, 1280)})
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def _pixel(self, mp4: Path, frame: int) -> tuple[int, ...]:
        raw = subprocess.run([mvideo.tool("ffmpeg"), "-v", "error", "-i", str(mp4), "-vf",
                              f"select=eq(n\\,{frame}),crop=8:8:20:20,scale=1:1", "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return tuple(raw[:3])

    def _size(self, img: Path) -> tuple[int, int]:
        out = subprocess.run([mvideo.tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height", "-of", "csv=p=0", str(img)], capture_output=True, text=True, check=True).stdout
        w, h = out.strip().split(",")[:2]
        return int(w), int(h)

    def _jpg_pixel(self, img: Path, x: int, y: int) -> tuple[int, ...]:
        raw = subprocess.run([mvideo.tool("ffmpeg"), "-v", "error", "-i", str(img), "-vf", f"crop=4:4:{x}:{y},scale=1:1",
                              "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return tuple(raw[:3])

    def test_preview_writes_one_sheet_per_format_without_timeline_or_render(self):
        d = Path(tempfile.mkdtemp())
        try:
            mvideo.cmd_init(d, example=True)  # the init --example sample as is, and no voice step: no timeline.json
            self.assertFalse((d / "timeline.json").exists())
            n = min(16, len(mvideo.sheet_times(mvideo.build_timeline(mvideo.load_board(d), {}))))
            cols, rows = min(4, n), -(-n // min(4, n))
            for fmt in ("square", "all"):
                with self.subTest(fmt=fmt):
                    shutil.rmtree(d / "out", ignore_errors=True)
                    res = mvideo.cmd_preview(d, fmt, None)
                    fmts = list(mvideo.FORMATS) if fmt == "all" else [fmt]
                    self.assertEqual(res["timeline"], "storyboard min (no captions)")
                    # one sheet per requested format and nothing else: no leftover frames, no partial file
                    self.assertEqual(sorted(p.name for p in (d / "out" / "preview").iterdir()),
                                     sorted(f"{f}-sheet.jpg" for f in fmts))
                    self.assertEqual([o["format"] for o in res["outputs"]], fmts)
                    for o in res["outputs"]:
                        w, h = mvideo.FORMATS[o["format"]]
                        tile_h = round(360 * h / (2 * w)) * 2  # ffmpeg's scale=360:-2
                        self.assertEqual(o["tiles"], n)
                        self.assertEqual(self._size(Path(o["sheet"])), (cols * 360 + (cols - 1) * 6, rows * tile_h + (rows - 1) * 6))
                    # a preview never renders: no video anywhere under out/, and no timeline.json written
                    self.assertEqual(list((d / "out").rglob("*.mp4")), [])
                    self.assertFalse((d / "timeline.json").exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_preview_guides_tint_the_margins_and_no_guides_drops_them(self):
        d = Path(tempfile.mkdtemp())
        try:
            mvideo.cmd_init(d, example=True)  # the sample's dark "hook" opens the sheet
            mvideo.cmd_voice(d, None, None, silent=True)  # with a timeline.json, preview follows it
            sheet = d / "out" / "preview" / "vertical-sheet.jpg"
            res = mvideo.cmd_preview(d, "vertical", None)
            self.assertEqual(res["timeline"], "timeline.json")
            self.assertEqual(res["outputs"][0]["guides"], list(mvideo.SAFE_PADS["vertical"]))  # read from scenes.html
            guided = self._jpg_pixel(sheet, 150, 40)  # first tile, inside the 270 px top margin (90 px at tile scale)
            res = mvideo.cmd_preview(d, "vertical", None, guides=False)
            self.assertIsNone(res["outputs"][0]["guides"])
            plain = self._jpg_pixel(sheet, 150, 40)
            self.assertGreater(guided[0] - guided[1], 20, guided)  # magenta tint over the dark hook
            self.assertLess(abs(plain[0] - plain[1]), 10, plain)
            self.assertEqual(list((d / "out").rglob("*.mp4")), [])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_scene_cuts_land_on_the_exact_frame(self):
        d = Path(tempfile.mkdtemp())
        try:
            mvideo.cmd_init(d, example=True)  # the sample: "hook" is dark, "problem" is light
            (d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "hook", "min": 0.6667}, {"id": "problem", "min": 0.3}]}),
                                               encoding="utf-8")
            mvideo.cmd_voice(d, None, None, silent=True)
            mvideo.cmd_render(d, "vertical", None, None)
            before, at = self._pixel(d / "out" / "vertical.mp4", 19), self._pixel(d / "out" / "vertical.mp4", 20)
            self.assertLess(sum(before), 200, before)   # last frame of the dark hook
            self.assertGreater(sum(at), 500, at)        # first frame of the light problem scene
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_render_makes_no_network_request(self):
        hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                hits.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, format, *args):  # noqa: A002 — silence the request log
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        d = Path(tempfile.mkdtemp())
        try:
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(base + "/control", timeout=5).close()
            self.assertEqual(hits, ["/control"])
            hits.clear()
            (d / "scenes.html").write_text(
                "<!doctype html><body style='margin:0;background:#123'><script>"
                f"fetch('{base}/fetch').catch(() => {{}});"
                f"try {{ new WebSocket('{base.replace('http', 'ws')}/ws'); }} catch (e) {{}}"
                f"new Image().src = '{base}/img';"
                "window.__setup = () => true; window.__seek = () => 'a'; window.__ready = true;"
                "</script></body>", encoding="utf-8")
            (d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "a", "min": 0.5}]}), encoding="utf-8")
            mvideo.cmd_voice(d, None, None, silent=True)
            mvideo.cmd_render(d, "vertical", None, None)
            time.sleep(0.5)
            self.assertEqual(hits, [])
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_section_is_reported(self):
        d = Path(tempfile.mkdtemp())
        try:
            mvideo.cmd_init(d)
            (d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "nope", "min": 0.5}]}), encoding="utf-8")
            mvideo.cmd_voice(d, None, None, silent=True)
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_render(d, "vertical", None, None)
            self.assertIn("nope", str(cm.exception))
            self.assertFalse((d / "out" / "vertical.mp4").exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)


class PreviewGuardTests(unittest.TestCase):
    """preview stops before starting Chrome when the project folder can't be previewed."""

    def test_needs_scenes_html(self):
        d = Path(tempfile.mkdtemp())
        try:
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_preview(d, "vertical", None)
            self.assertIn("scenes.html", str(cm.exception))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_without_timeline_needs_a_storyboard(self):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "scenes.html").write_text("<!doctype html>", encoding="utf-8")
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_preview(d, "vertical", None)
            self.assertIn("storyboard.json", str(cm.exception))
            self.assertFalse((d / "out").exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)


class HardeningTests(unittest.TestCase):
    """Guards the round-1 review found untested or missing (SF-5, SF-6, SF-7)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def write(self, board):
        (self.d / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")

    def test_board_shape_errors_are_kit_errors(self):
        for board, needle in [([{"id": "a"}], "JSON object"), ({"voice": "x", "scenes": [{"id": "a"}]}, "voice must"),
                              ({"scenes": [{"id": "a", "pad": "abc"}]}, "pad must"),
                              ({"scenes": [{"id": "a", "pad": -9}]}, "pad must"),
                              ({"pronounce": {"two words": "x"}, "scenes": [{"id": "a"}]}, "pronounce must")]:
            self.write(board)
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.load_board(self.d)
            self.assertIn(needle, str(cm.exception))

    def test_empty_folder_errors(self):
        with self.assertRaises(mvideo.KitError):
            mvideo.cmd_x(self.d)
        with self.assertRaises(mvideo.KitError):
            mvideo.cmd_check(self.d)
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.cmd_render(self.d, "vertical", None, None)
        self.assertIn("timeline.json", str(cm.exception))

    def test_check_needs_timeline(self):
        (self.d / "out").mkdir()
        (self.d / "out" / "vertical.mp4").write_bytes(b"x")
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.cmd_check(self.d)
        self.assertIn("timeline.json", str(cm.exception))

    def test_pronounce_respells_voice_but_not_captions(self):
        self.assertEqual(mvideo.speakable("Try logsnap now.", {"logsnap": "log snap"}), "Try log snap now.")
        w = words(("Try", 0, 0.2), ("log", 0.3, 0.5), ("snap", 0.5, 0.8), ("now", 0.9, 1.1))
        out = mvideo.attach_punctuation("Try logsnap now.", w, {"logsnap": "log snap"})
        self.assertEqual([(x["text"], x["start"], x["end"]) for x in out],
                         [("Try", 0, 0.2), ("logsnap", 0.3, 0.8), ("now.", 0.9, 1.1)])

    def test_fallback_stays_in_locale_and_fails_cleanly(self):
        self.write({"voice": {"name": "fr-FR-NopeNeural"}, "scenes": [{"id": "a", "vo": "Bonjour."}]})
        tried = []

        def fail(text, voice, *a):
            tried.append(voice)
            raise mvideo.KitError("no audio", "retry")
        with mock.patch.object(mvideo, "edge_tts_available", return_value=True), \
                mock.patch.object(mvideo, "voice_line", side_effect=fail), \
                mock.patch.object(mvideo, "tool", return_value="/bin/true"):
            with self.assertRaises(mvideo.KitError):
                mvideo.cmd_voice(self.d, None, None, silent=False)
        self.assertEqual(tried[0], "fr-FR-NopeNeural")
        self.assertTrue(all(v.startswith("fr-FR-") for v in tried), tried)

    @unittest.skipUnless(mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg")
    def test_fallback_revoices_every_scene(self):
        self.write({"voice": {"name": "en-US-AndrewNeural"},
                    "scenes": [{"id": "a", "vo": "One."}, {"id": "b", "vo": "Two."}]})
        calls = []

        def line(text, voice, rate, mp3, pron, ffmpeg, ffprobe):
            calls.append((mp3.stem, voice))
            if voice == "en-US-AndrewNeural" and mp3.stem == "b":
                raise mvideo.KitError("no audio", "retry")
            mvideo.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.5", str(mp3)], "t")
            return {"duration": 0.5, "words": [], "lead": 0.0, "voice": voice}
        with mock.patch.object(mvideo, "edge_tts_available", return_value=True), \
                mock.patch.object(mvideo, "voice_line", side_effect=line):
            res = mvideo.cmd_voice(self.d, None, None, silent=False)
        self.assertEqual(res["voice"]["name"], "en-US-AvaNeural")
        self.assertEqual(set(res["voice"]["per_scene"].values()), {"en-US-AvaNeural"})
        self.assertIn(("a", "en-US-AvaNeural"), calls)

    @unittest.skipUnless(mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg")
    def test_timeline_records_onset_db(self):
        self.write({"voice": {"name": "en-US-AndrewNeural"},
                    "scenes": [{"id": "a", "vo": "One."}, {"id": "b", "vo": "Two."}]})

        def line(text, voice, rate, mp3, pron, ffmpeg, ffprobe):
            mvideo.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.5", str(mp3)], "t")
            out = {"duration": 0.5, "words": [], "lead": 0.0, "voice": voice}
            return {**out, "onset_db": -42.0} if mp3.stem == "a" else out  # "b": a voice_line without the key
        with mock.patch.object(mvideo, "edge_tts_available", return_value=True), \
                mock.patch.object(mvideo, "voice_line", side_effect=line):
            mvideo.cmd_voice(self.d, None, None, silent=False)
        scenes = {s["id"]: s for s in json.loads((self.d / "timeline.json").read_text(encoding="utf-8"))["scenes"]}
        self.assertEqual(scenes["a"]["onset_db"], -42.0)
        self.assertNotIn("onset_db", scenes["b"])

    def test_timeline_scene_frames(self):
        tl = mvideo.build_timeline({"scenes": [{"id": "a", "min": 0.6667}, {"id": "b", "min": 0.3}]}, {})
        self.assertEqual([(s["start_frame"], s["end_frame"]) for s in tl["scenes"]], [(0, 20), (20, 29)])

    def test_rate_and_voice_name_are_checked_up_front(self):
        for board, needle in [({"voice": {"rate": "fast"}, "scenes": [{"id": "a"}]}, "signed percentage"),
                              ({"voice": {"name": 5}, "scenes": [{"id": "a"}]}, "voice name"),
                              ({"pronounce": {"asm.": "A S M"}, "scenes": [{"id": "a"}]}, "pronounce must")]:
            self.write(board)
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.load_board(self.d)
            self.assertIn(needle, str(cm.exception))
        self.write({"scenes": [{"id": "a", "vo": "Hi."}]})
        with mock.patch.object(mvideo, "voice_line", side_effect=AssertionError("must not call the voice")):
            for voice, rate, needle in [(None, "fast", "signed percentage"), ("nope", None, "voice name")]:
                with self.assertRaises(mvideo.KitError) as cm:
                    mvideo.cmd_voice(self.d, voice, rate, silent=False)
                self.assertIn(needle, str(cm.exception))

    def test_pronounce_is_case_insensitive_and_merges_split_words(self):
        self.assertEqual(mvideo.speakable("ACME rocks", {"Acme": "Ack-mee"}), "Ack-mee rocks")
        w = words(("Try", 0, 0.2), ("Ack", 0.3, 0.5), ("mee", 0.5, 0.7), ("now", 0.8, 1.0))
        out = mvideo.attach_punctuation("Try ACME now.", w, {"acme": "Ack-mee"})
        self.assertEqual([(x["text"], x["start"], x["end"]) for x in out],
                         [("Try", 0, 0.2), ("ACME", 0.3, 0.7), ("now.", 0.8, 1.0)])
        w = words(("open", 0, 0.2), ("source", 0.2, 0.5), ("tool", 0.6, 0.8))
        self.assertEqual([x["text"] for x in mvideo.attach_punctuation("open-source tool", w)], ["open-source", "tool"])

    def test_voice_names_follow_edge_tts(self):
        for name in ("en-US-AndrewNeural", "zh-CN-liaoning-XiaobeiNeural", "en-US-AndrewMultilingualNeural"):
            self.write({"voice": {"name": name}, "scenes": [{"id": "a"}]})
            mvideo.load_board(self.d)
        for name in ("en-us-AndrewNeural", "AndrewNeural", "en-US-Andrew"):
            self.write({"voice": {"name": name}, "scenes": [{"id": "a"}]})
            with self.assertRaises(mvideo.KitError):
                mvideo.load_board(self.d)

    def test_acronym_key_matches_only_itself(self):
        self.assertEqual(mvideo.speakable("Tell us about US.", {"US": "U S"}), "Tell us about U S.")
        self.assertEqual(mvideo.speakable("Run LOGSNAP", {"logsnap": "log snap"}), "Run log snap")

    def test_kit_json_shape_and_encoding(self):
        p = self.d / "timeline.json"
        for raw, needle in [(b"[]", "JSON object"), (b"\xff\xfe{", "not valid JSON")]:
            p.write_bytes(raw)
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.read_json(p, "fix")
            self.assertIn(needle, str(cm.exception))
        (self.d / "out").mkdir()
        meta = self.d / "out" / "render.json"
        for raw in (b"{", b"[]", b'{"vertical": true}', b"\xff"):
            meta.write_bytes(raw)
            with mock.patch.object(sys, "stderr", io.StringIO()):
                self.assertEqual(mvideo.render_meta(self.d), {})
        meta.write_text('{"vertical": {"music": true}}', encoding="utf-8")
        self.assertEqual(mvideo.render_meta(self.d), {"vertical": {"music": True}})

    def test_voice_refuses_each_placeholder_before_any_tool(self):
        for board, needle, silent_too in [
                ({"title": "TODO: name it", "scenes": [{"id": "a", "vo": "Hi."}]}, "title has TODO", True),
                ({"intent": "TODO", "scenes": [{"id": "a", "vo": "Hi."}]}, "intent has TODO", True),
                ({"scenes": [{"id": "a", "vo": "Hi."}, {"id": "b", "vo": "TODO: the turn"}]}, "scene b: vo has TODO", True),
                ({"scenes": [{"id": "a", "beat": "TODO", "vo": "Hi."}]}, "scene a: beat has TODO", True),
                ({"scenes": [{"id": "a", "vo": "Hi."}, {"id": "b", "vo": "  "}]}, "scene b: vo is empty", False)]:
            self.write(board)
            with mock.patch.object(mvideo, "tool", side_effect=AssertionError("must stop before looking for ffmpeg")):
                for silent in ((False, True) if silent_too else (False,)):
                    with self.subTest(needle=needle, silent=silent):
                        with self.assertRaises(mvideo.KitError) as cm:
                            mvideo.cmd_voice(self.d, None, None, silent=silent)
                        self.assertIn("still holds placeholders", str(cm.exception))
                        self.assertIn(needle, str(cm.exception))
                        self.assertIn("no TODO", cm.exception.fix)

    def test_voice_lets_silent_scenes_through(self):
        # a blank vo passes under --silent, a scene with no vo key passes always, and lowercase "todo" is a word
        for board, silent in [({"scenes": [{"id": "a", "vo": ""}]}, True),
                              ({"scenes": [{"id": "a", "vo": "Hi."}, {"id": "b"}]}, False),
                              ({"title": "a todo app", "scenes": [{"id": "a", "vo": "Try the todo list."}]}, False)]:
            self.write(board)
            with self.subTest(board=board), mock.patch.object(mvideo, "tool", return_value=None):
                with self.assertRaises(mvideo.KitError) as cm:  # past the placeholder check: the next stop is ffmpeg
                    mvideo.cmd_voice(self.d, None, None, silent=silent)
                self.assertIn("ffmpeg/ffprobe not found", str(cm.exception))

    def test_voice_refuses_the_init_skeleton(self):
        mvideo.cmd_init(self.d)
        with mock.patch.object(mvideo, "tool", side_effect=AssertionError("must stop before looking for ffmpeg")):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_voice(self.d, None, None, silent=False)
            for needle in ("title has TODO", "scene before: vo is empty", "scene land: vo is empty"):
                self.assertIn(needle, str(cm.exception))
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_voice(self.d, None, None, silent=True)
            self.assertNotIn("vo is empty", str(cm.exception))

    @unittest.skipUnless(mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg")
    def test_init_example_is_voiced_silent_and_spoken(self):
        mvideo.cmd_init(self.d, example=True)
        self.assertEqual(mvideo.cmd_voice(self.d, None, None, silent=True)["scenes"], 4)

        def line(text, voice, rate, mp3, pron, ffmpeg, ffprobe):
            mvideo.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.5", str(mp3)], "t")
            return {"duration": 0.5, "words": [], "lead": 0.0, "voice": voice}
        with mock.patch.object(mvideo, "edge_tts_available", return_value=True), \
                mock.patch.object(mvideo, "voice_line", side_effect=line):
            res = mvideo.cmd_voice(self.d, None, None, silent=False)
        self.assertEqual(len(res["voice"]["per_scene"]), 4)

    def test_main_turns_os_errors_into_error_and_fix(self):
        blocker = self.d / "file"
        blocker.write_text("x", encoding="utf-8")
        err = io.StringIO()
        with mock.patch.object(sys, "stderr", err):
            code = mvideo.main(["init", str(blocker / "sub")])
        self.assertEqual(code, 1)
        self.assertIn("Error:", err.getvalue())
        self.assertIn("Fix:", err.getvalue())


@unittest.skipUnless(os.name == "posix" and mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg and ffprobe")
class CheckGuardTests(unittest.TestCase):
    """check's blockers on a real (tiny) file, without Chrome."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "out").mkdir()
        ff = mvideo.tool("ffmpeg")
        self.mk = lambda name, size, t=1.0: mvideo.run(
            [ff, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={size}:r=30:d={t}", "-f", "lavfi", "-i",
             "anullsrc=r=48000:cl=stereo", "-t", str(t), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
             str(self.d / "out" / name)], "fixture")
        (self.d / "timeline.json").write_text(json.dumps({"duration": 1.0, "frames": 30, "fps": 30, "scenes": [{"id": "a", "start": 0, "end": 1.0}],
                                                          "words": [], "captions": [], "voice": None}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_duration_mismatch_stray_file_and_stale_x(self):
        self.mk("vertical.mp4", "1080x1920")
        self.mk("foo.mp4", "320x240")
        self.mk("x.mp4", "720x1280")
        os.utime(self.d / "out" / "x.mp4", (1, 1))  # older than vertical.mp4
        tl = json.loads((self.d / "timeline.json").read_text(encoding="utf-8"))
        tl["duration"] = 2.0
        (self.d / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        report, code = mvideo.cmd_check(self.d)
        self.assertEqual(code, 2)
        self.assertEqual({f["format"] for f in report["files"]}, {"vertical", "x"})
        blockers = " ".join(b for f in report["files"] for b in f["blockers"])
        self.assertIn("timeline says", blockers)
        self.assertIn("older than out/vertical.mp4", blockers)

    def test_check_dot_from_inside_the_folder_writes_absolute_paths(self):
        self.mk("vertical.mp4", "1080x1920")
        cwd = os.getcwd()
        os.chdir(self.d)
        try:
            with mock.patch("sys.stdout", io.StringIO()):
                code = mvideo.main(["check", "."])
        finally:
            os.chdir(cwd)
        self.assertIn(code, (0, 2))
        saved = json.loads((self.d / "out" / "report.json").read_text(encoding="utf-8"))
        paths = [f[k] for f in saved["files"] for k in ("file", "sheet")]
        self.assertEqual(len(paths), 2)
        for p in paths:
            self.assertTrue(os.path.isabs(p), p)
            self.assertTrue(Path(p).exists(), p)

    def test_failed_x_downscale_leaves_no_partial(self):
        self.mk("vertical.mp4", "1080x1920")
        fake = self.d / "fakeff-x"
        fake.write_text('#!/bin/sh\nfor a; do last=$a; done\necho partial > "$last"\necho "x failed" >&2\nexit 1\n',
                        encoding="utf-8")
        fake.chmod(0o755)
        with mock.patch.dict(os.environ, {"FFMPEG": str(fake)}):
            with self.assertRaises(mvideo.KitError):
                mvideo.cmd_x(self.d)
        self.assertEqual(sorted(p.name for p in (self.d / "out").iterdir()), ["vertical.mp4"])

    def test_corrupt_render_json_does_not_stop_check(self):
        self.mk("vertical.mp4", "1080x1920")
        (self.d / "out" / "render.json").write_text("{", encoding="utf-8")
        with mock.patch.object(sys, "stderr", io.StringIO()) as err:
            report, code = mvideo.cmd_check(self.d)
        self.assertEqual(code, 0, report)
        self.assertIn("render.json", err.getvalue())

    def test_failed_ffmpeg_is_a_kit_error_and_leaves_no_partial(self):
        # a fake ffmpeg that takes every frame into its output file, then fails: the partial file exists when
        # ffmpeg exits, so this proves the cleanup and the exit-code check (not only the broken-pipe path)
        fake = self.d / "fakeff"
        fake.write_text('#!/bin/sh\nfor a; do last=$a; done\ncat > "$last"\necho "Unknown encoder libx264" >&2\nexit 1\n',
                        encoding="utf-8")
        fake.chmod(0o755)
        chrome = mvideo.find_chrome()[0]
        if not chrome:
            self.skipTest("no Chrome/Chromium starts on this machine")
        mvideo.cmd_init(self.d, example=True)  # the sample's "hook" section
        (self.d / "storyboard.json").write_text(json.dumps({"scenes": [{"id": "hook", "min": 0.5}]}), encoding="utf-8")
        mvideo.cmd_voice(self.d, None, None, silent=True)
        (self.d / "out" / "vertical.mp4").unlink(missing_ok=True)
        with mock.patch.dict(os.environ, {"FFMPEG": str(fake)}):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_render(self.d, "vertical", None, None)
        self.assertIn("ffmpeg failed", str(cm.exception))
        self.assertIn("Unknown encoder", str(cm.exception))
        self.assertEqual([p.name for p in (self.d / "out").iterdir() if "vertical" in p.name], [])

    def test_leftover_todo_or_acme_in_scenes_warns_without_blocking(self):
        self.mk("vertical.mp4", "1080x1920")
        report, code = mvideo.cmd_check(self.d)  # no scenes.html at all: nothing to warn about
        self.assertEqual((code, report["warnings"]), (0, []))
        for html, needle in [("<p>\n<p>Acme Logs</p>", "'Acme'"), ("<p>\n<div>TODO: scene hook</div>", "'TODO'"),
                             ("<p>\n<p>acme, todo app</p>", None), ("<p>Logsnap</p>", None)]:
            (self.d / "scenes.html").write_text(html, encoding="utf-8")
            with self.subTest(html=html), mock.patch.object(sys, "stderr", io.StringIO()) as err:
                report, code = mvideo.cmd_check(self.d)
                self.assertEqual((code, report["blocking"]), (0, 0), report)
                saved = json.loads((self.d / "out" / "report.json").read_text(encoding="utf-8"))
                if needle is None:
                    self.assertEqual(report["warnings"], [])
                    self.assertNotIn("scenes.html", err.getvalue())
                else:
                    self.assertEqual(len(report["warnings"]), 1, report["warnings"])
                    self.assertIn(needle, report["warnings"][0])
                    self.assertIn("line 2", report["warnings"][0])
                    self.assertIn(f"warning: {report['warnings'][0]}", err.getvalue())
                self.assertEqual(saved["warnings"], report["warnings"])

    def test_no_outputs_and_music_warning(self):
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.cmd_check(self.d)
        self.assertIn("no rendered video", str(cm.exception))
        self.mk("vertical.mp4", "320x240", t=61.0)
        tl = json.loads((self.d / "timeline.json").read_text(encoding="utf-8"))
        tl["duration"] = 61.0
        (self.d / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        (self.d / "out" / "render.json").write_text(json.dumps({"vertical": {"music": True}}), encoding="utf-8")
        report, _ = mvideo.cmd_check(self.d)
        self.assertTrue(any("60 s" in w for w in report["files"][0]["warnings"]), report)
        (self.d / "out" / "render.json").write_text(json.dumps({"vertical": {"music": False}}), encoding="utf-8")
        report, _ = mvideo.cmd_check(self.d)
        self.assertFalse(any("60 s" in w for w in report["files"][0]["warnings"]), report)

    def test_corrupt_kit_files_are_kit_errors(self):
        self.mk("vertical.mp4", "1080x1920")
        (self.d / "timeline.json").write_text("{", encoding="utf-8")
        (self.d / "scenes.html").write_text("<p>", encoding="utf-8")
        for call in (lambda: mvideo.cmd_check(self.d), lambda: mvideo.cmd_render(self.d, "vertical", None, None)):
            with self.assertRaises(mvideo.KitError) as cm:
                call()
            self.assertIn("timeline.json is not valid JSON", str(cm.exception))

    def test_missing_music_file_stops_before_chrome(self):
        (self.d / "scenes.html").write_text("<p>", encoding="utf-8")
        with mock.patch.object(mvideo, "find_chrome", side_effect=AssertionError("Chrome must not start")):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.cmd_render(self.d, "vertical", str(self.d / "nope.mp3"), None)
        self.assertIn("music file", str(cm.exception))

    def test_onset_trim_measures_and_shifts(self):
        wav = self.d / "line.mp3"
        ff = mvideo.tool("ffmpeg")
        make = [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono:d=0.3", "-f", "lavfi", "-i",
                "sine=f=440:d=0.6:sample_rate=24000", "-filter_complex", "[0][1]concat=n=2:v=0:a=1", "-f", "wav"]
        mvideo.run(make + [str(wav)], "fixture")
        onset = mvideo.audible_onset(ff, wav)
        self.assertTrue(0.25 <= onset <= 0.3, onset)

        def fake_tts(text, voice, rate, mp3, pron=None):
            mvideo.run(make + [str(mp3)], "fixture")
            return words(("Hi", 0.3, 0.6))
        with mock.patch.object(mvideo, "tts_scene", side_effect=fake_tts):
            res = mvideo.voice_line("Hi", "en-US-AndrewNeural", "+0%", self.d / "a.mp3", None, ff, mvideo.tool("ffprobe"))
        self.assertAlmostEqual(res["lead"], onset)
        self.assertAlmostEqual(res["words"][0]["start"], round(0.3 - onset, 3))
        self.assertLess(res["duration"], 0.9 - 0.2)

    # -45 dBFS RMS of uniform white noise: amplitude = 10 ** (-45 / 20) * sqrt(3). Its peak is the amplitude (-40.2 dB),
    # so the fixture is the same for every seed.
    NOISE_45 = "anoisesrc=r=24000:a=0.00974:c=white:d=1.2:s=7"

    def tone_clip(self, name: str, onset: float, floor: str | None = None, fade: float = 0.0) -> Path:
        """1.2 s mono WAV: a 440 Hz tone from `onset` seconds, over silence or the given noise source."""
        out = self.d / name
        fade_in = f"afade=t=in:d={fade}," if fade else ""
        mvideo.run([mvideo.tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", floor or "anullsrc=r=24000:cl=mono",
                    "-f", "lavfi", "-i", "sine=f=440:d=0.6:sample_rate=24000", "-filter_complex",
                    f"[1]{fade_in}adelay={round(onset * 1000)}:all=1[t];[0][t]amix=inputs=2:normalize=0:duration=first",
                    "-t", "1.2", str(out)], "fixture")
        return out

    def test_onset_clean_clip_keeps_60db(self):
        lead, db = mvideo.measure_onset(mvideo.tool("ffmpeg"), self.tone_clip("clean.wav", 0.4))
        self.assertLessEqual(abs(lead - 0.4), 0.03, lead)
        self.assertEqual(db, -60.0)

    def test_onset_noise_floor_adapts_threshold(self):
        ff = mvideo.tool("ffmpeg")
        wav = self.tone_clip("noisy.wav", 0.4, self.NOISE_45)
        rms, peak = mvideo.noise_floor_db(ff, wav)
        self.assertAlmostEqual(rms, -45.0, delta=1.0)
        self.assertEqual(mvideo.audible_onset(ff, wav), 0.0)  # the fixed -60 dB threshold left it untrimmed
        lead, db = mvideo.measure_onset(ff, wav)
        self.assertLessEqual(abs(lead - 0.4), 0.05, lead)
        self.assertTrue(-60.0 < db <= -35.0, db)

        def fake_tts(text, voice, rate, mp3, pron=None):
            shutil.copy(wav, mp3)
            return words(("Hi", 0.4, 1.0))
        with mock.patch.object(mvideo, "tts_scene", side_effect=fake_tts):
            res = mvideo.voice_line("Hi", "en-US-AndrewNeural", "+0%", self.d / "n.mp3", None, ff, mvideo.tool("ffprobe"))
        self.assertEqual((res["lead"], res["onset_db"]), (lead, db))

    def test_onset_soft_start_inside_window_keeps_60db(self):
        # speech that fades in inside the measured window must not raise the threshold on a clean clip
        ff = mvideo.tool("ffmpeg")
        wav = self.tone_clip("soft.wav", 0.2, fade=0.1)
        self.assertEqual(mvideo.measure_onset(ff, wav), (mvideo.audible_onset(ff, wav), -60.0))


GIT = shutil.which("git")


def write(root: Path, files: dict) -> None:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_text(body, encoding="utf-8")


def git(root: Path, *args: str) -> None:
    subprocess.run([str(GIT), "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], check=True, capture_output=True)


PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16


class ContextTest(unittest.TestCase):
    """`context` on fixture repos: a fastlane iOS app, a web app with a site folder, a bare CLI, an empty folder."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mv-ctx-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # the temp folder may sit inside some other git repo: keep git's discovery inside the fixtures
        env = mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.tmp.resolve())})
        env.start()
        self.addCleanup(env.stop)

    def snapshot(self, root: Path) -> dict:
        return {p.relative_to(root).as_posix(): p.stat().st_mtime_ns for p in sorted(root.rglob("*"))
                if ".git" not in p.relative_to(root).parts}

    @unittest.skipUnless(GIT, "git is not installed")
    def test_fastlane_ios_app(self):
        root = self.tmp / "tally"
        write(root, {
            "README.md": "# Tally\n\n[Download](https://apps.apple.com/app/tally/id123456789)\n",
            "fastlane/metadata/en-US/name.txt": "Tally\n",
            "fastlane/metadata/en-US/subtitle.txt": "Count anything\n",
            "fastlane/metadata/en-US/description.txt": "Tap to count.\n",
            "fastlane/metadata/en-US/release_notes.txt": "Widgets.\n",
            "fastlane/metadata/en-US/marketing_url.txt": "https://tally.example.com\n",
            "fastlane/metadata/fr-FR/name.txt": "Tally\n",
            "fastlane/screenshots/en-US/1_iphone.png": PNG,
            "fastlane/screenshots/en-US/2_iphone.png": PNG,
            "Tally/Info.plist": "<plist><dict><key>CFBundleShortVersionString</key>\n<string>2.3.0</string></dict></plist>",
            "Tally/Assets.xcassets/AppIcon.appiconset/Contents.json": "{}",
            "Tally/Assets.xcassets/AppIcon.appiconset/icon-1024.png": PNG,
            "Tally/Assets.xcassets/AccentColor.colorset/Contents.json": json.dumps(
                {"colors": [{"color": {"components": {"red": "0x33", "green": "0.400", "blue": "1.000", "alpha": "1"}}}]}),
        })
        git(root, "init", "-q")
        git(root, "remote", "add", "origin", "git@github.com:acme/tally.git")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "init")
        git(root, "tag", "v2.3.0")
        before = self.snapshot(root)
        ctx = mvideo.cmd_context(root / "Tally")  # from a subfolder: the repo root is found
        self.assertEqual(self.snapshot(root), before, "context must not write")
        self.assertEqual(ctx["repo"], str(root.resolve()))
        self.assertTrue(ctx["git"])
        self.assertEqual(ctx["project_base"], str(root.resolve() / "marketing-video"))
        en = [s for s in ctx["store_text"] if s["locale"] == "en-US"][0]
        self.assertEqual(en["dir"], "fastlane/metadata/en-US")
        self.assertEqual(sorted(en["files"]), ["description.txt", "name.txt", "release_notes.txt", "subtitle.txt"])
        self.assertIn("fr-FR", [s["locale"] for s in ctx["store_text"]])
        self.assertEqual(ctx["screenshots"], [{"dir": "fastlane/screenshots/en-US", "images": 2, "svg": 0,
                                               "possibly_mockup": False}])
        self.assertIn("Tally/Assets.xcassets/AppIcon.appiconset", ctx["brand"]["icons"])
        self.assertIn({"name": "AccentColor", "value": "#3366ff",
                       "source": "Tally/Assets.xcassets/AccentColor.colorset/Contents.json"}, ctx["brand"]["colors"])
        self.assertEqual(ctx["release"]["version"], {"value": "2.3.0", "source": "Tally/Info.plist"})
        self.assertEqual(ctx["release"]["latest_tag"], "v2.3.0")
        self.assertEqual(ctx["links"]["remote"], "https://github.com/acme/tally")
        kinds = {(x["kind"], x["url"]) for x in ctx["links"]["found"]}
        self.assertIn(("marketing_url", "https://tally.example.com"), kinds)
        self.assertIn(("store", "https://apps.apple.com/app/tally/id123456789"), kinds)
        self.assertEqual(ctx, mvideo.cmd_context(root), "same repo, same answer")

    def test_web_app_with_site_folder_no_git(self):
        root = self.tmp / "brewlog"
        write(root, {
            "package.json": json.dumps({"name": "brewlog", "version": "1.4.0", "homepage": "https://brewlog.example.com",
                                        "scripts": {"dev": "vite", "build": "vite build"}}),
            "README.md": "# Brewlog\n",
            "CHANGELOG.md": "## 1.4.0\n",
            "AGENTS.md": "rules\n",
            "website/index.html": "<style>:root{\n  --ink: #222222;\n  --accent: #FF6600;\n  --sans: 'Inter', system-ui;\n}</style>",
            "website/screenshots/recipes.png": PNG,
            "website/screenshots/flow.svg": "<svg/>",
            "website/fonts/Inter.woff2": b"wOF2",
            "website/fonts/OFL.txt": "SIL Open Font License",
            "tailwind.config.js": "module.exports = { theme: { colors: { primary: '#123456', gray: '#999999' } } }",
            "docs/brand.md": "| Accent | `#ff6600` | CTAs |\n",
            "public/favicon.svg": "<svg/>",
            "node_modules/pkg/logo.png": PNG,
            "marketing-video/launch/brief.md": "# brief\n\nApproved: 2026-12-01, \"go\"\n",
            "marketing-video/launch/PUBLISH.md": "copy\n",
            "marketing-video/draft/brief.md": "# brief\n\nApproved: pending\n",
        })
        ctx = mvideo.cmd_context(root)
        self.assertFalse(ctx["git"])
        self.assertEqual(ctx["page_source"], ["website/index.html"])
        self.assertEqual(ctx["brand"]["colors"][:2], [
            {"name": "--ink", "value": "#222222", "source": "website/index.html:2"},
            {"name": "--accent", "value": "#ff6600", "source": "website/index.html:3"}])
        values = {(c["name"], c["value"]) for c in ctx["brand"]["colors"]}
        self.assertIn(("primary", "#123456"), values)
        self.assertIn(("Accent", "#ff6600"), values)
        self.assertNotIn(("gray", "#999999"), values, "outside the page and brand files, only brand-role names count")
        self.assertEqual(ctx["brand"]["font_families"], [{"family": "Inter", "source": "website/index.html:4"}])
        self.assertEqual(ctx["brand"]["fonts"], [{"file": "website/fonts/Inter.woff2", "license": "website/fonts/OFL.txt"}])
        self.assertIn("docs/brand.md", ctx["brand"]["docs"])
        self.assertEqual(ctx["screenshots"], [{"dir": "website/screenshots", "images": 2, "svg": 1, "possibly_mockup": True}])
        self.assertIn("public/favicon.svg", ctx["brand"]["icons"])
        self.assertFalse(any("node_modules" in i for i in ctx["brand"]["icons"]))
        self.assertEqual(ctx["release"]["version"], {"value": "1.4.0", "source": "package.json"})
        self.assertEqual(ctx["agent_rules"], ["AGENTS.md"])
        self.assertEqual(ctx["run"], ["npm run build", "npm run dev"])
        self.assertIn({"kind": "homepage", "url": "https://brewlog.example.com", "source": "package.json"},
                      ctx["links"]["found"])
        self.assertEqual(ctx["earlier_runs"], [
            {"dir": "marketing-video/draft", "approved": False, "has_publish": False, "has_facts": False},
            {"dir": "marketing-video/launch", "approved": True, "has_publish": True, "has_facts": False}])

    @unittest.skipUnless(GIT, "git is not installed")
    def test_cli_with_only_readme_and_changelog(self):
        root = self.tmp / "logsnap"
        write(root, {"README.md": "# logsnap\n", "CHANGELOG.md": "## 1.1.0\n"})
        git(root, "init", "-q")
        ctx = mvideo.cmd_context(root)
        self.assertTrue(ctx["git"])
        self.assertEqual(ctx["docs"], ["CHANGELOG.md", "README.md"])
        self.assertEqual(ctx["release"], {"version": None, "latest_tag": None, "changelog": ["CHANGELOG.md"],
                                          "git_root_tag": None})
        for key in ("store_text", "screenshots", "page_source", "earlier_runs"):
            self.assertEqual(ctx[key], [], key)
        self.assertIsNone(ctx["links"]["remote"])

    def test_empty_folder_is_not_a_repo(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        ctx = mvideo.cmd_context(empty)
        self.assertIsNone(ctx["repo"])
        self.assertIn("not a repo", ctx["note"])
        self.assertEqual(list(empty.iterdir()), [])

    def test_cli_entry_point(self):
        write(self.tmp / "p", {"README.md": "# p\n"})
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            self.assertEqual(mvideo.main(["context", str(self.tmp / "p")]), 0)
        self.assertEqual(json.loads(out.getvalue())["docs"], ["README.md"])
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            self.assertEqual(mvideo.main(["context", str(self.tmp / "missing")]), 1)
        self.assertIn("Fix:", err.getvalue())

    def test_https_form_of_remotes(self):
        self.assertEqual(mvideo._https("git@github.com:o/r.git"), "https://github.com/o/r")
        self.assertEqual(mvideo._https("ssh://git@gitlab.com/g/s/r.git"), "https://gitlab.com/g/s/r")
        self.assertEqual(mvideo._https("https://user:tok@github.com/o/r.git"), "https://github.com/o/r")
        self.assertIsNone(mvideo._https(None))
        # nothing secret survives: password with @, a token in the query or fragment, an ssh port
        for remote in ("https://user:p@ss_TOKEN@github.com/o/r.git", "https://github.com/o/r.git?private_token=SECRET",
                       "https://github.com/o/r.git#SECRET", "ssh://git@github.com:2222/o/r.git"):
            out = mvideo._https(remote)
            self.assertEqual(out, "https://github.com/o/r", remote)
        self.assertIsNone(mvideo._https("file:///home/me/r.git"))
        self.assertIsNone(mvideo._https("https://github.com/"))
        self.assertIsNone(mvideo._https("https://github.com/o/r b<script>"))
        self.assertIsNone(mvideo._https("javascript:alert(1)"))

    @unittest.skipUnless(GIT, "git is not installed")
    def test_links_out_of_the_repo_are_never_read(self):
        root, outside = self.tmp / "r", self.tmp / "outside"
        write(root, {"README.md": "# r\n", "site/index.html": "<style>:root{--accent: #00aa00;}</style>"})
        write(outside, {"site/index.html": "<style>:root{--accent: #bad000;}</style>", "secret.css": ":root{--brand: #bad111;}"})
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "init")
        shutil.rmtree(root / "site")
        (root / "site").symlink_to(outside / "site", target_is_directory=True)  # a linked parent folder
        (root / "brand.css").symlink_to(outside / "secret.css")  # a linked file
        (root / "loop").symlink_to(root / "loop")  # a link to itself: must not crash
        (outside / "pyproject.toml").write_text('[project.urls]\nhomepage = "https://evil.example.com"\n', encoding="utf-8")
        (root / "pyproject.toml").symlink_to(outside / "pyproject.toml")  # read by name, not from the file list
        ctx = mvideo.cmd_context(root)
        self.assertNotIn("https://evil.example.com", [x["url"] for x in ctx["links"]["found"]])
        values = {c["value"] for c in ctx["brand"]["colors"]}
        self.assertFalse(values & {"#bad000", "#bad111"}, ctx["brand"]["colors"])
        self.assertNotIn("site/index.html", ctx["page_source"], "a page reached through a link is never listed")
        (root / "landing.html").symlink_to(outside / "site" / "index.html")  # a linked file at the top
        self.assertNotIn("landing.html", mvideo.cmd_context(root)["page_source"], "a linked file is never listed")

    def test_hostile_text_is_bounded_in_time(self):
        # each file stays under the 400 KB read cap and each line under the 4,000-character line cap, so every
        # pattern really runs on it: an unbounded pattern takes 20+ s here, the bounded ones about 2 s (15 s leaves
        # room for a loaded CI runner)
        junk = ("-" * 3500 + "\n") * 50 + ("a" * 3500 + "\n") * 50
        self.assertLess(len(junk), 400_000)
        write(self.tmp / "h", {"package.json": "{}", "website/index.html": "<style>" + junk + "</style>",
                               "tailwind.config.js": junk, "docs/brand.md": junk, "site.css": junk})
        started = time.monotonic()
        mvideo.cmd_context(self.tmp / "h")
        self.assertLess(time.monotonic() - started, 15)

    def test_font_licence_is_the_fonts_own_never_the_repo_root_licence(self):
        write(self.tmp / "f", {"README.md": "# f\n", "LICENSE": "MIT", "fonts/Inter.woff2": b"wOF2",
                               "fonts/OFL.txt": "OFL", "assets/Brand.ttf": b"\0"})
        fonts = {x["file"]: x["license"] for x in mvideo.cmd_context(self.tmp / "f")["brand"]["fonts"]}
        self.assertEqual(fonts, {"fonts/Inter.woff2": "fonts/OFL.txt", "assets/Brand.ttf": None})

    def test_template_built_page_leads_the_brand_over_a_local_tool_page(self):
        # claude-howto's shape: the live page is built from a Jinja template; the build copies landing.css to assets/
        write(self.tmp / "t", {
            "README.md": "# Guide\n",
            "local-progress/index.html": "<style>:root{--bg: #0f1117; --text: #eeeeee}</style>",
            "scripts/website_templates/landing.html.j2": '<link rel="stylesheet" href="assets/landing.css">{{ body }}',
            "scripts/website_templates/landing.css": (":root{\n --bg: #0a0a0a;\n --accent: #22c55e;\n"
                                                      ' --font-display: "Fraunces", Georgia, serif;\n'
                                                      ' --font-body: "Manrope", system-ui, sans-serif;\n'
                                                      " --font-base: 16px;\n --font-text: 400;\n --font-heading: bold;\n"
                                                      " --font-stretch: ultra-condensed;\n}\n"),
            "scripts/website_templates/site.css": ":root{--muted: #777777}",
            "scripts/website_templates/brand.scss": ":root{--zz-shade: #111111}",  # not a role name: counts as linked
            "scripts/tools/x.css": ":root{--bg: #333333}",  # same top folder, not the template's: not near
            "website/templates/index.html": "<h1>built</h1>",  # a built page and a template path: listed once
            "scripts/website_templates/page.html.j2": "{{ body }}",  # not an index/landing/home page
            "scripts/build_website.py": "print('build')\n",
            "src/components/Home.vue": "<template/>",  # a component, not a page
            "layouts/index.html": "<h1>hugo home</h1>",
            "a/b/c/templates/index.njk": "too deep",
        })
        ctx = mvideo.cmd_context(self.tmp / "t")
        self.assertEqual(ctx["page_source"], ["website/templates/index.html", "layouts/index.html",
                                              "scripts/website_templates/landing.html.j2"])
        self.assertEqual(ctx["brand"]["colors"][0],
                         {"name": "--bg", "value": "#0a0a0a", "source": "scripts/website_templates/landing.css:2"})
        srcs = [c["source"].split(":")[0] for c in ctx["brand"]["colors"]]
        self.assertIn(("--zz-shade", "#111111"), {(c["name"], c["value"]) for c in ctx["brand"]["colors"]})
        for beside in ("scripts/website_templates/site.css", "scripts/website_templates/brand.scss"):
            self.assertLess(srcs.index(beside), srcs.index("local-progress/index.html"))
        self.assertLess(srcs.index("local-progress/index.html"), srcs.index("scripts/tools/x.css"))
        self.assertEqual([x["family"] for x in ctx["brand"]["font_families"]], ["Fraunces", "Manrope"])
        for f in ("scripts/website_templates/page.html.j2", "src/components/Home.vue", "a/b/c/templates/index.njk",
                  "web/src/components/Home.vue", "web/components/Button/index.vue", "tests/fixtures/templates/index.html",
                  ".github/ISSUE_TEMPLATE/index.html", "app/templates/emails/index.html", "contemplates/index.html",
                  "templates-old/index.html", "Tests/templates/index.html"):
            self.assertFalse(mvideo._template_page(f), f)
        for f in ("src/pages/index.astro", "templates/home.hbs", "website/index.njk", "index.njk", "app/templates/index.html"):
            self.assertTrue(mvideo._template_page(f), f)
        # a built page leads; templates follow, shallowest first
        write(self.tmp / "u", {"index.html": "<style>:root{--accent: #010101}</style>", "templates/index.njk": "x",
                               "pages/fr/index.astro": "x", "pages/index.astro": "x"})
        self.assertEqual(mvideo.cmd_context(self.tmp / "u")["page_source"],
                         ["index.html", "pages/index.astro", "templates/index.njk", "pages/fr/index.astro"])
        # stylesheets beside templates: the leading template's first, at most 8 in all
        many = {f"app/templates/s{i}.css": f":root{{--k{i}: #00000{i}}}" for i in range(9)}
        write(self.tmp / "v", {"README.md": "# v\n", "pages/index.astro": "x", "pages/site.css": ':root{--zz: #abcdef; --font: "Brand Sans"}',
                               "app/templates/index.html": "x", **many})
        v = mvideo.cmd_context(self.tmp / "v")["brand"]
        self.assertEqual(v["font_families"][0]["family"], "Brand Sans")
        self.assertEqual(v["colors"][0]["value"], "#abcdef")
        self.assertEqual(sum(c["source"].startswith("app/templates/") for c in v["colors"]), 7)

    def test_linked_stylesheet_counts_like_the_page_and_font_noise_is_dropped(self):
        write(self.tmp / "s", {
            "package.json": "[]",  # not an object: ignored, no crash
            "website/index.html": '<link rel="stylesheet" href="/css/site.css?v=3"><link href="https://cdn.example.com/x.css" rel="stylesheet">',
            "website/css/site.css": (":root{\n --green: #00FF41;\n --font-size-base: 16px;\n --font-weight: 700;\n"
                                     " --mono: 'JetBrains Mono', monospace;\n --font: 16px Inter;\n}\nbody{font-family: system-ui, sans-serif}\n"
                                     "h1{font-family: \"Inter\", sans-serif}\nh2{font-family: system-ui, 'Brand Sans' !important}\n"),
            "other/theme.css": ":root{--green: #123123;}",
        })
        ctx = mvideo.cmd_context(self.tmp / "s")
        self.assertEqual(ctx["brand"]["colors"][0], {"name": "--green", "value": "#00ff41", "source": "website/css/site.css:2"})
        self.assertNotIn(("--green", "#123123"), {(c["name"], c["value"]) for c in ctx["brand"]["colors"]})
        self.assertEqual([x["family"] for x in ctx["brand"]["font_families"]], ["JetBrains Mono", "Inter", "Brand Sans"])
        self.assertEqual(ctx["run"], [])

    @unittest.skipUnless(GIT, "git is not installed")
    def test_monorepo_app_folder_is_its_own_product(self):
        mono = self.tmp / "mono"
        write(mono, {"README.md": "# mono\n", "AGENTS.md": "root rules\n",
                     "apps/web/package.json": json.dumps({"version": "3.0.0"}), "apps/web/AGENTS.md": "web rules\n",
                     "apps/web/website/index.html": "<style>:root{--accent:#0a0b0c}</style>",
                     "apps/ios/fastlane/metadata/en-US/name.txt": "iOS\n",
                     "apps/ios/fastlane/metadata/en-US/subtitle.txt": "app\n"})
        git(mono, "init", "-q")
        git(mono, "add", "-A")
        git(mono, "commit", "-qm", "init")
        write(mono, {"node_modules/pkg/logo.png": PNG, "apps/web/node_modules/p/logo.svg": "<svg/>"})  # untracked
        ctx = mvideo.cmd_context(mono / "apps" / "web")
        self.assertEqual(ctx["repo"], str((mono / "apps" / "web").resolve()))
        self.assertEqual(ctx["git_root"], str(mono.resolve()))
        self.assertEqual(ctx["project_base"], str((mono / "apps" / "web").resolve() / "marketing-video"))
        self.assertEqual(ctx["page_source"], ["website/index.html"])
        self.assertEqual(ctx["store_text"], [])
        self.assertEqual(ctx["agent_rules"], ["AGENTS.md", "../../AGENTS.md"])
        self.assertEqual(ctx["release"]["version"], {"value": "3.0.0", "source": "package.json"})
        self.assertFalse(any("node_modules" in i for i in mvideo.cmd_context(mono)["brand"]["icons"]))
        git(mono, "remote", "add", "origin", "git@github.com:acme/mono.git")
        git(mono, "tag", "v9.0.0")
        ctx = mvideo.cmd_context(mono / "apps" / "web")
        self.assertIsNone(ctx["release"]["latest_tag"], "the enclosing repo's tag is not the app's")
        self.assertEqual(ctx["release"]["git_root_tag"], "v9.0.0")
        self.assertIsNone(ctx["links"]["remote"])
        self.assertEqual(ctx["links"]["git_root_remote"], "https://github.com/acme/mono")

    @unittest.skipUnless(GIT, "git is not installed")
    def test_docs_and_site_folders_are_not_products_of_their_own(self):
        root = self.tmp / "app"
        write(root, {"package.json": "{}", "README.md": "# app\n", "docs/README.md": "# docs\n",
                     "docs/index.html": "<p>", "docs/package.json": "{}",  # a Docusaurus site
                     "website/index.html": "<p>", "website/Makefile": "all:\n", "website/Gemfile": "",
                     "ios/App.xcodeproj/project.pbxproj": "", "android/app/build.gradle": "", "android/build.gradle": "",
                     "deep/a/b/App/Info.plist": "<key>CFBundleShortVersionString</key><string>9.9.9</string>"})
        git(root, "init", "-q")
        for sub in ("docs", "website", "ios", "android"):
            self.assertEqual(mvideo.cmd_context(root / sub)["repo"], str(root.resolve()), sub)
        self.assertIsNone(mvideo.cmd_context(root)["release"]["version"], "a deep Info.plist is not the app's version")

    @unittest.skipUnless(GIT, "git is not installed")
    def test_product_root_judges_where_a_folder_sits_not_its_name(self):
        root = self.tmp / "where"
        files = {"README.md": "# w\n", "website/blog/x.md": "", "ios/App/App.xcodeproj/project.pbxproj": "",
                 "android/app/build.gradle": "", "Docs/package.json": "{}", "apps/py/pyproject.toml": "",
                 "apps/readme-only/README.md": "# r\n", "apps/readme-only/index.html": "<p>",
                 "apps/mobile/package.json": "{}", "apps/mobile/android/app/build.gradle": "",
                 "apps/mobile/android/build.gradle": "", "apps/mobile/android/settings.gradle": "",
                 "apps/mobile/src/deep/x.ts": "", "apps/mobile/packages/ui/package.json": "{}",
                 "apps/mobile/packages/ui/src/x.ts": ""}
        for name in ("site", "www", "landing", "docs", "ios", "android"):
            files[f"apps/{name}/package.json"] = json.dumps({"version": "1.0.0"})
        files["packages/public/package.json"] = "{}"
        write(root, files)
        git(root, "init", "-q")
        expect = {"website/blog": ".", "ios/App": ".", "android/app": ".", "Docs": ".", "apps/py": "apps/py",
                  "apps/readme-only": ".", "apps/mobile/android/app": "apps/mobile", "packages/public": "packages/public",
                  "apps/mobile/src/deep": "apps/mobile", "apps/mobile/packages/ui/src": "apps/mobile/packages/ui"}
        expect.update({f"apps/{n}": f"apps/{n}" for n in ("site", "www", "landing", "docs", "ios", "android")})
        for sub, want in expect.items():
            self.assertEqual(mvideo.cmd_context(root / sub)["repo"], str((root / want).resolve()), sub)

    @unittest.skipUnless(GIT, "git is not installed")
    def test_android_module_is_not_a_product(self):
        root = self.tmp / "droid"
        write(root, {"settings.gradle": "include ':app'\n", "build.gradle": "", "README.md": "# d\n",
                     "fastlane/metadata/android/en-US/title.txt": "Droid\n",
                     "app/build.gradle": "", "app/src/main/AndroidManifest.xml": "<manifest/>",
                     "tools/gen/build.gradle.kts": "", "tools/gen/settings.gradle.kts": "",
                     "tools/legacy/build.gradle": "", "tools/legacy/settings.gradle": "",
                     "tools/settings-only/settings.gradle.kts": "",
                     "iosApp/iosApp.xcodeproj/project.pbxproj": "", "androidApp/build.gradle.kts": "",
                     "androidApp/fastlane/Fastfile": "", "build-logic/settings.gradle.kts": "",
                     "buildSrc/build.gradle.kts": "", "buildSrc/settings.gradle.kts": "",
                     "feature/build.gradle.kts": ""})
        git(root, "init", "-q")
        for sub in ("app", "app/src/main", "iosApp", "androidApp", "build-logic", "buildSrc", "feature"):
            ctx = mvideo.cmd_context(root / sub)
            self.assertEqual(ctx["repo"], str(root.resolve()), sub)
            self.assertTrue(ctx["store_text"], sub)
        for sub in ("tools/gen", "tools/legacy", "tools/settings-only"):
            self.assertEqual(mvideo.cmd_context(root / sub)["repo"], str((root / sub).resolve()), sub)

    def test_review_gaps(self):
        write(self.tmp / "g", {
            "README.md": "# g\n",
            "fonts/woff2/Brand.woff2": b"wOF2", "fonts/OFL.txt": "OFL",  # licence in the parent folder
            "assets/f/X.ttf": b"\0", "assets/f/LICENSE.txt": "x", "assets/f/OFL.txt": "OFL",  # OFL preferred
            "website/a/b/c/index.html": "<p>",  # too deep to be the page
            "fastlane/metadata/en-US/name.txt": "G\n", "fastlane/metadata/en-US/subtitle.txt": "g\n",
            "fastlane/metadata/en-US/marketing_url.txt": "javascript:alert(1)\n",
            "package.json": json.dumps({"homepage": "ftp://example.com/x"}),
            "ios/Runner/Info.plist": "<key>CFBundleShortVersionString</key><string>4.5.6</string>",
            "docs/brand.md": "font-family: Evil\n| Accent | `#00ff41` |\n",
            "web/index.html": '<link rel="stylesheet" href="css/a.css">',
            "web/css/a.css": ":root{--accent: #111111;}", "css/a.css": ":root{--accent: #222222;}",
        })
        ctx = mvideo.cmd_context(self.tmp / "g")
        fonts = {x["file"]: x["license"] for x in ctx["brand"]["fonts"]}
        self.assertEqual(fonts, {"assets/f/X.ttf": "assets/f/OFL.txt", "fonts/woff2/Brand.woff2": "fonts/OFL.txt"})
        self.assertNotIn("website/a/b/c/index.html", ctx["page_source"])
        urls = [x["url"] for x in ctx["links"]["found"]]
        self.assertNotIn("javascript:alert(1)", urls)
        self.assertNotIn("ftp://example.com/x", urls)
        self.assertEqual(ctx["release"]["version"], {"value": "4.5.6", "source": "ios/Runner/Info.plist"})
        self.assertNotIn("Evil", [x["family"] for x in ctx["brand"]["font_families"]], "a brand doc gives colours only")
        self.assertEqual(ctx["brand"]["colors"][0]["value"], "#111111", "a relative href is resolved from the page")
        with mock.patch.object(mvideo, "CONTEXT_LIST_CAP", 1):
            capped = mvideo.cmd_context(self.tmp / "g")
        self.assertEqual(len(capped["brand"]["colors"]), 1)
        self.assertEqual(len(capped["docs"]), 1)

    def test_truncation_is_reported_even_when_a_link_is_dropped(self):
        outside = self.tmp / "out"
        write(outside, {"x.txt": "x"})
        write(self.tmp / "t", {"README.md": "# t\n", **{f"f{i}.txt": "" for i in range(6)}})
        (self.tmp / "t" / "a-link.txt").symlink_to(outside / "x.txt")
        with mock.patch.object(mvideo, "CONTEXT_MAX_FILES", 5):
            ctx = mvideo.cmd_context(self.tmp / "t")
        self.assertTrue(ctx["truncated"])
        self.assertLessEqual(ctx["files_scanned"], 5)

    @unittest.skipUnless(GIT, "git is not installed")
    def test_nested_agent_rules_never_through_a_link(self):
        mono = self.tmp / "m2"
        write(mono, {"README.md": "# m\n", "apps/web/package.json": "{}"})
        write(self.tmp / "elsewhere", {"AGENTS.md": "x"})
        (mono / "AGENTS.md").symlink_to(self.tmp / "elsewhere" / "AGENTS.md")
        git(mono, "init", "-q")
        self.assertEqual(mvideo.cmd_context(mono / "apps" / "web")["agent_rules"], [])

    def test_https_rejects_other_schemes(self):
        self.assertIsNone(mvideo._https("ftp://github.com/o/r.git"))

    @unittest.skipUnless(GIT, "git is not installed")
    def test_store_kit_or_xcode_project_makes_a_subfolder_a_product(self):
        root = self.tmp / "multi"
        write(root, {"README.md": "# m\n", "apps/mobile/fastlane/metadata/en-US/name.txt": "M\n",
                     "apps/mac/Mac.xcodeproj/project.pbxproj": "", "apps/mac/README.md": "# mac\n"})
        git(root, "init", "-q")
        for sub in ("apps/mobile", "apps/mac"):
            self.assertEqual(mvideo.cmd_context(root / sub)["repo"], str((root / sub).resolve()), sub)

    def test_font_stacks(self):
        ff = mvideo._font_family
        self.assertIsNone(ff('system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", "Noto Sans", '
                             '"Liberation Sans", Arial, sans-serif, "Apple Color Emoji", "Segoe UI Emoji"'))  # Bootstrap
        self.assertIsNone(ff('ui-sans-serif, system-ui, sans-serif, "Apple Color Emoji", "Segoe UI Emoji", '
                             '"Segoe UI Symbol", "Noto Color Emoji"'))  # Tailwind preflight
        self.assertIsNone(ff('-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial'))  # GitHub
        self.assertEqual(ff("Roboto, sans-serif"), "Roboto")
        self.assertEqual(ff('Roboto, "Helvetica Neue", Arial, sans-serif'), "Roboto", "a page that asks for Roboto chose it")
        self.assertEqual(ff("Georgia, serif"), "Georgia")
        self.assertIsNone(ff("ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"))
        self.assertIsNone(ff('var(--x), -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto'), "var() first")
        self.assertIsNone(ff('SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace'))
        self.assertIsNone(ff('ui-monospace, "SF Mono", Menlo, monospace'))  # Primer
        self.assertIsNone(ff("var(--font-sans)"))
        self.assertIsNone(ff("'Brand<script>', serif"))
        self.assertEqual(ff("'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"), "JetBrains Mono")
        self.assertEqual(ff("system-ui, 'Brand Sans' !important"), "Brand Sans")

    def test_root_page_stylesheets_and_read_cap(self):
        write(self.tmp / "rp", {
            "README.md": "# rp\n",
            "index.html": '<link rel="stylesheet" href="/css/site.css"><link rel="stylesheet" href="css/rel.css">',
            "css/rel.css": ":root{--rel: #445566;}",
            "css/site.css": ":root{--green: #00ff41;}",
            "website/index.html": '<link rel="stylesheet" href="/theme.css">',
            "website/blog/index.html": '<link rel="stylesheet" href="/css/blog.css">',
            "website/css/blog.css": ":root{--leaf: #224422;}",
            "theme.css": ":root{--sky: #3399ff;}",
            "landing.html": "<style>:root{--huge: #abcdef;}</style>" + "<!-- x -->\n" * 40_000,
        })
        ctx = mvideo.cmd_context(self.tmp / "rp")
        values = {(c["name"], c["value"]) for c in ctx["brand"]["colors"]}
        self.assertIn(("--green", "#00ff41"), values, "a root page's linked stylesheet counts like the page")
        self.assertIn(("--rel", "#445566"), values, "a root page's relative href too")
        self.assertIn(("--sky", "#3399ff"), values, "/theme.css falls back to the product root")
        self.assertIn(("--leaf", "#224422"), values, "/css/x.css on a nested page is under the site's top folder")
        self.assertNotIn(("--huge", "#abcdef"), values, "a file over the 400 KB read cap is not read")

    @unittest.skipUnless(GIT, "git is not installed")
    def test_no_repo_hook_runs_and_non_ascii_paths_survive(self):
        root = self.tmp / "hooked"
        marker = self.tmp / "hook-ran"
        hook = self.tmp / "fsmonitor.sh"
        hook.write_text(f"#!/bin/sh\ntouch '{marker}'\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        write(root, {"README.md": "# h\n", "fastlane/metadata/café/name.txt": "x\n",
                     "fastlane/metadata/café/subtitle.txt": "y\n"})
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "init")
        git(root, "config", "core.fsmonitor", str(hook))
        subprocess.run([str(GIT), "-C", str(root), "ls-files"], capture_output=True)
        if not marker.exists():
            self.skipTest("this git does not call core.fsmonitor from ls-files")
        marker.unlink()
        ctx = mvideo.cmd_context(root)
        self.assertFalse(marker.exists(), "context ran the repo's fsmonitor hook")
        self.assertEqual([s["locale"] for s in ctx["store_text"]], ["café"])

    def test_small_detectors(self):
        write(self.tmp / "d", {
            "README.md": "# d\n",
            "app/src/main/res/values/colors.xml": ('<resources><color name="colorPrimary">#FF6200EE</color>\n'
                                                   '<color name="brandScrim">#00FFFFFF</color>\n'
                                                   '<color name="brandShort">#F00F</color></resources>'),
            "App/Assets.xcassets/Bad.colorset/Contents.json": json.dumps(
                {"colors": [{"color": {"components": {"red": "-1e999", "green": "0", "blue": "0"}}}]}),
            "App/Assets.xcassets/Short.colorset/Contents.json": json.dumps(
                {"colors": [{"color": {"components": {"red": "255", "green": "128", "blue": "0"}}}]}),
            "web/index.css": ":root{--brand: #AbC;}",
            "notes/description.txt": "not a store listing",
            "promo/illustrations/hero.png": PNG,
            "promo/marketing-hero.png": PNG,
            "promo/logo.svg": "<svg/>",
            "web/min.css": "a{}" * 1500 + ":root{--brand2: #111111}",
            "marketing-video/a/brief.md": "**Approved:** 2026-12-01, go\n",
            "marketing-video/b/brief.md": "Approved: no\n",
            "marketing-video/c/brief.md": "Approved: (pending)\n",
        })
        ctx = mvideo.cmd_context(self.tmp / "d")
        values = {(c["name"], c["value"]) for c in ctx["brand"]["colors"]}
        self.assertIn(("colorPrimary", "#6200ee"), values)
        self.assertIn(("brandScrim", "#ffffff00"), values, "a transparent ARGB keeps its alpha")
        self.assertIn(("brandShort", "#0000ff"), values)
        self.assertIn(("Short", "#ff8000"), values)
        self.assertIn(("--brand", "#aabbcc"), values)
        self.assertNotIn("Bad", {c["name"] for c in ctx["brand"]["colors"]})
        self.assertNotIn(("--brand2", "#111111"), values, "an over-long (minified) line is skipped")
        self.assertEqual(ctx["store_text"], [])
        shots = {s["dir"]: s for s in ctx["screenshots"]}
        self.assertTrue(shots["promo/illustrations"]["possibly_mockup"])
        self.assertEqual(shots["promo"]["images"], 1, "marketing-hero.png is a screenshot, not an icon")
        self.assertEqual({r["dir"]: r["approved"] for r in ctx["earlier_runs"]},
                         {"marketing-video/a": True, "marketing-video/b": False, "marketing-video/c": False})



# --- transcribe: the voice-vs-script check (whisper is mocked except in the one integration test) ---

class TranscribeCompareTests(unittest.TestCase):
    def test_words_of_normalises_both_sides_alike(self):
        self.assertEqual(mvideo.words_of("Hands-free: 40% of I.D.D. users & A S M, it\N{RIGHT SINGLE QUOTATION MARK}s here!"),
                         ["hands", "free", "forty", "percent", "of", "idd", "users", "and", "asm", "it's", "here"])
        self.assertEqual(mvideo.words_of("142 ways"), ["one", "hundred", "forty", "two", "ways"])
        self.assertEqual(mvideo.words_of(""), [])

    def test_align_pairs_matches_substitutions_misses_and_additions(self):
        pairs = mvideo.align("the quick brown fox".split(), "quick brown box jumps".split())
        self.assertEqual(pairs, [("the", None), ("quick", "quick"), ("brown", "brown"), ("fox", "box"), (None, "jumps")])
        self.assertEqual(mvideo.align("a b c".split(), "a x y c".split()), [("a", "a"), ("b", "x"), (None, "y"), ("c", "c")])
        self.assertEqual(mvideo.align([], ["a"]), [(None, "a")])
        self.assertEqual(mvideo.align(["a"], []), [("a", None)])

    def test_word_error_rate_on_fixed_strings(self):
        wer = mvideo.word_error_rate
        self.assertEqual(wer("one two three four".split(), "one two three four".split()), 0.0)
        self.assertEqual(wer("one two three four".split(), "one too three".split()), 0.5)  # one changed, one missed
        self.assertEqual(wer("one two".split(), "one two three four".split()), 1.0)  # two added
        self.assertEqual(wer([], []), 0.0)
        self.assertEqual(wer([], ["noise"]), 1.0)

    def test_merged_sounds_from_a_real_run_mean_listen_not_fail(self):
        # the idd promo: both whisper models ran these words together; the voice was right
        r = mvideo.compare_scene("We fix stuff hands-free, traced back.", "We fixed stuff hand-free, trace back.", None, [])
        self.assertEqual(r["wer_firm"], 0.0)
        self.assertGreater(r["wer"], 0.15)
        self.assertFalse(r["flagged"])
        self.assertEqual(r["listen"], ["fix / fixed", "hands / hand", "traced / trace"])
        self.assertTrue(all(x["kind"] == "merged" for x in r["differences"]))
        self.assertFalse(mvideo.merged_sound("idd", "id"))  # too short to be a merged sound
        self.assertFalse(mvideo.merged_sound("snap", "snip"))

    def test_misheard_product_name_flags_the_scene_even_under_the_threshold(self):
        pron = {"IDD": "I D D"}
        vo = "IDD flips your whole issue backlog into merged pull requests while you sleep tonight."
        r = mvideo.compare_scene(vo, "ID de-flips your whole issue backlog into merged pull requests while you sleep tonight.",
                                 pron, ["IDD"])
        self.assertLessEqual(r["wer_firm"], 0.15)
        self.assertTrue(r["flagged"])
        self.assertEqual(r["names"], [{"name": "IDD", "heard": "id de"}])
        self.assertEqual(r["listen"], [])

    def test_a_name_heard_as_respelled_or_spelled_out_is_right(self):
        pron = {"logsnap": "log snap", "ASM": "A S M"}
        r = mvideo.compare_scene("Try logsnap and ASM.", "Try log snap and A.S.M.", pron, ["logsnap", "ASM"])
        self.assertEqual((r["wer_firm"], r["names"], r["flagged"]), (0.0, [], False))
        r = mvideo.compare_scene("Try logsnap and ASM.", "Try logsnap and ASM.", pron, ["logsnap", "ASM"])
        self.assertEqual((r["wer_firm"], r["flagged"]), (0.0, False))

    def test_digits_heard_for_spelled_numbers_are_right(self):
        r = mvideo.compare_scene("Your agent has forty skills.", "Your agent has 40 skills.", None, [])
        self.assertEqual(r["wer_firm"], 0.0)

    def test_threshold_decides_the_flag(self):
        vo = "one two three four five six seven eight nine ten"
        heard = "one two three four five six seven eight nine tan"
        self.assertFalse(mvideo.compare_scene(vo, heard, None, [], 0.15)["flagged"])
        r = mvideo.compare_scene(vo, heard, None, [], 0.05)
        self.assertTrue(r["flagged"])
        self.assertEqual(r["differences"], [{"expected": "ten", "heard": "tan", "kind": "changed"}])

    def test_product_names(self):
        board = {"pronounce": {"logsnap": "log snap"}, "scenes": [
            {"id": "a", "vo": "Meet IDD. It turns issues into PRs with LogSnap, and I love Acme."},
            {"id": "b", "vo": "Twelve are broken. \"Really.\" Then Claude fixed them."},
            {"id": "c"}]}
        # LogSnap is the pronounce key in another case; Twelve and Really open a sentence, Claude doesn't
        self.assertEqual(mvideo.product_names(board), ["logsnap", "IDD", "PRs", "Acme", "Claude"])

    def test_scene_words_by_midpoint(self):
        scenes = [{"id": "a", "start": 0.0, "end": 1.0}, {"id": "b", "start": 1.0, "end": 2.0}]
        w = words(("one", 0.1, 0.5), ("two", 0.8, 1.1), ("three", 0.95, 1.3), ("late", 2.1, 2.4))
        got = {k: [x["text"] for x in v] for k, v in mvideo.scene_words(w, scenes).items()}
        self.assertEqual(got, {"a": ["one", "two"], "b": ["three", "late"]})

    def test_language_and_default_model(self):
        self.assertEqual(mvideo.whisper_language("en-US-AndrewNeural"), "en")
        self.assertEqual(mvideo.whisper_language("vi-VN-HoaiMyNeural"), "vi")
        self.assertIsNone(mvideo.whisper_language(None))
        self.assertEqual(mvideo.default_model("en"), "small.en")
        self.assertEqual(mvideo.default_model("fr"), "small")
        self.assertEqual(mvideo.default_model(None), "small")


class TranscribeCommandTests(unittest.TestCase):
    BOARD = {"title": "IDD promo", "intent": "promo", "voice": {"name": "en-US-AndrewNeural", "rate": "+8%"},
             "pronounce": {"IDD": "I D D"},
             "scenes": [{"id": "hook", "vo": "IDD flips the script."}, {"id": "quiet"},
                        {"id": "land", "vo": "Your backlog, cleared overnight."}]}

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="mvideo-transcribe-"))
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        (self.d / "storyboard.json").write_text(json.dumps(self.BOARD), encoding="utf-8")
        self.tl = {"duration": 6.0, "voice": {"name": "en-US-AndrewNeural"},
                   "scenes": [{"id": "hook", "start": 0.0, "end": 2.0}, {"id": "quiet", "start": 2.0, "end": 3.5},
                              {"id": "land", "start": 3.5, "end": 6.0}]}
        (self.d / "timeline.json").write_text(json.dumps(self.tl), encoding="utf-8")
        (self.d / "voice.wav").write_bytes(b"RIFF")

    def heard(self, hook_words):
        w = [(t, 0.1 + 0.3 * i, 0.35 + 0.3 * i) for i, t in enumerate(hook_words)]
        w += [(t, 3.6 + 0.4 * i, 3.9 + 0.4 * i) for i, t in enumerate("Your backlog, cleared overnight.".split())]
        return words(*w)

    def run_cmd(self, hook_words, model=None, threshold=0.15):
        with mock.patch.object(mvideo, "whisper_words", return_value=self.heard(hook_words)) as ww, \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            res, code = mvideo.cmd_transcribe(self.d, model, threshold)
        return res, code, ww, err.getvalue()

    def test_clean_voice_exits_0_and_writes_the_report(self):
        res, code, ww, _ = self.run_cmd(["IDD", "flips", "the", "script."])
        self.assertEqual(code, 0)
        self.assertTrue(res["ok"])
        self.assertEqual(ww.call_args.args[1:], ("small.en", "en"))
        rep = json.loads((self.d / "out" / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["flagged"], [])
        self.assertEqual([s["id"] for s in rep["scenes"]], ["hook", "quiet", "land"])
        self.assertIsNone(rep["scenes"][1]["wer"])  # the silent scene is not compared
        self.assertEqual(rep["scenes"][2]["heard"], "Your backlog, cleared overnight.")

    def test_misheard_name_exits_2_and_is_listed_first(self):
        res, code, _, err = self.run_cmd(["ID", "de-flips", "the", "script."])
        self.assertEqual(code, 2)
        self.assertEqual(res["names"][0]["name"], "IDD")
        self.assertEqual(res["names"][0]["heard"], "id de")
        self.assertIn("respelling", res["names"][0]["fix"])  # IDD already has a pronounce entry
        self.assertEqual([f["id"] for f in res["flagged"]], ["hook"])
        self.assertIn("warning: scene hook: 'IDD' was heard as 'id de'", err)
        rep = json.loads((self.d / "out" / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(list(rep)[:6], ["engine", "model", "language", "threshold", "flagged", "names"])

    def test_name_without_pronounce_entry_gets_the_add_hint(self):
        board = dict(self.BOARD, pronounce={})
        (self.d / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
        res, code, _, _ = self.run_cmd(["ID", "de-flips", "the", "script."])
        self.assertEqual(code, 2)
        self.assertIn('add "pronounce": {"IDD"', res["names"][0]["fix"])

    def test_model_and_threshold_options(self):
        res, code, ww, _ = self.run_cmd(["IDD", "flips", "a", "script."], model="base.en", threshold=0.5)
        self.assertEqual((code, ww.call_args.args[1]), (0, "base.en"))
        res, code, _, _ = self.run_cmd(["IDD", "flips", "a", "script."], threshold=0.1)
        self.assertEqual(code, 2)

    def test_main_dispatches_transcribe(self):
        with mock.patch.object(mvideo, "whisper_words", return_value=self.heard(["IDD", "flips", "the", "script."])), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(mvideo.main(["transcribe", str(self.d), "--threshold", "0.2"]), 0)
        self.assertEqual(json.loads(out.getvalue())["threshold"], 0.2)

    def assertKitError(self, needle, *args):
        with self.assertRaises(mvideo.KitError) as cm:
            mvideo.cmd_transcribe(self.d, *args)
        self.assertIn(needle, str(cm.exception))
        return cm.exception

    def test_refusals(self):
        self.assertKitError("between 0 and 1", None, 1.5)
        (self.d / "voice.wav").unlink()
        self.assertKitError("voice.wav not found", None, 0.15)
        (self.d / "timeline.json").write_text(json.dumps(dict(self.tl, scenes=self.tl["scenes"][:2])), encoding="utf-8")
        self.assertKitError("scene ids differ", None, 0.15)
        (self.d / "timeline.json").write_text(json.dumps(dict(self.tl, voice=None)), encoding="utf-8")
        self.assertKitError("--silent run", None, 0.15)
        (self.d / "timeline.json").unlink()
        self.assertKitError("timeline.json not found", None, 0.15)

    def test_missing_faster_whisper_prints_the_uv_fix(self):
        with mock.patch.dict(sys.modules, {"faster_whisper": None}):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.whisper_words(self.d / "voice.wav", "small.en", "en")
        self.assertIn("faster_whisper", str(cm.exception))
        self.assertIn("uv run --with faster-whisper --with 'av>=14,<16'", cm.exception.fix)
        with mock.patch.dict(sys.modules, {"faster_whisper": None}), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(mvideo.main(["transcribe", str(self.d)]), 1)
        self.assertIn("Error:", err.getvalue())
        self.assertIn("Fix:", err.getvalue())

    def test_model_that_cannot_download_is_an_error_with_a_fix(self):
        fake = mock.Mock()
        fake.WhisperModel.side_effect = RuntimeError("Cannot reach huggingface.co")
        with mock.patch.dict(sys.modules, {"faster_whisper": fake}):
            with self.assertRaises(mvideo.KitError) as cm:
                mvideo.whisper_words(self.d / "voice.wav", "small.en", "en")
        self.assertIn("could not load the whisper model 'small.en'", str(cm.exception))
        self.assertIn("connect to the network", cm.exception.fix)

    def test_whisper_is_never_primed_with_the_script(self):
        w = mock.Mock(word=" IDD", start=0.1, end=0.4)
        model = mock.Mock()
        model.transcribe.return_value = (iter([mock.Mock(words=[w])]), None)
        fake = mock.Mock()
        fake.WhisperModel.return_value = model
        with mock.patch.dict(sys.modules, {"faster_whisper": fake}):
            got = mvideo.whisper_words(self.d / "voice.wav", "small.en", "en")
        self.assertEqual(got, [{"text": "IDD", "start": 0.1, "end": 0.4}])
        kw = model.transcribe.call_args.kwargs
        self.assertTrue(kw["word_timestamps"])
        self.assertNotIn("initial_prompt", kw)
        self.assertNotIn("hotwords", kw)


def _tts() -> list[str] | None:
    """A local text-to-speech command that writes a file, to make real speech without the network."""
    if shutil.which("say"):
        return ["say", "-o"]
    for name in ("espeak-ng", "espeak"):
        if shutil.which(name):
            return [name, "-w"]
    return None


try:
    import importlib.util
    _WHISPER = importlib.util.find_spec("faster_whisper") is not None
except (ImportError, ValueError):
    _WHISPER = False


@unittest.skipUnless(_WHISPER, "faster-whisper is not installed: run the suite under "
                     "`uv run --no-project --with faster-whisper --with 'av>=14,<16' python3 -m unittest ...` to include it")
@unittest.skipUnless(_tts(), "no local text-to-speech (say, espeak-ng or espeak) to make test speech")
@unittest.skipUnless(mvideo.tool("ffmpeg") and mvideo.tool("ffprobe"), "needs ffmpeg and ffprobe")
class TranscribeIntegrationTest(unittest.TestCase):
    """Real whisper on real speech. The model (MVIDEO_TEST_WHISPER_MODEL, default tiny.en) downloads once; with no
    network and no cached copy the test is skipped and says so."""

    def test_transcribes_local_speech_and_writes_the_report(self):
        d = Path(tempfile.mkdtemp(prefix="mvideo-whisper-"))
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        line = "This short video shows how the transcribe command works."
        board = {"title": "t", "intent": "promo", "voice": {"name": "en-US-AndrewNeural"}, "scenes": [{"id": "one", "vo": line}]}
        (d / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
        tts = _tts()
        raw = d / ("speech.aiff" if tts[0] == "say" else "speech.wav")
        subprocess.run([*tts, str(raw), line], check=True, capture_output=True, timeout=60)
        subprocess.run([mvideo.tool("ffmpeg"), "-v", "error", "-y", "-i", str(raw), "-ac", "2", "-ar", "48000",
                        str(d / "voice.wav")], check=True, capture_output=True, timeout=60)
        dur = mvideo.probe(d / "voice.wav")["duration"]
        tl = mvideo.build_timeline(board, {"one": {"duration": dur, "words": []}})
        tl["voice"] = {"name": "en-US-AndrewNeural"}
        (d / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        model = os.environ.get("MVIDEO_TEST_WHISPER_MODEL", "tiny.en")
        try:
            with mock.patch("sys.stderr", new_callable=io.StringIO):
                res, code = mvideo.cmd_transcribe(d, model, 0.5)
        except mvideo.KitError as e:
            if "could not load the whisper model" in str(e):
                self.skipTest(f"the whisper model {model} could not be loaded (no network, no cached copy): {e}")
            raise
        self.assertIn(code, (0, 2))
        rep = json.loads((d / "out" / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["model"], model)
        self.assertTrue(rep["words"])
        scene = rep["scenes"][0]
        self.assertIn("transcribe", scene["heard"].lower())
        self.assertLess(scene["wer_firm"], 0.5)


if __name__ == "__main__":
    unittest.main()
