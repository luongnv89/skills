"""Tests for skills/country-city-video/scripts/ccvideo.py (stdlib unittest; run from meta/country-city-video:
python3 -m unittest discover -s tests -p 'test_*.py'). The render test runs only where ffmpeg and magick exist; no network."""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills" / "country-city-video" / "scripts" / "ccvideo.py"
sys.path.insert(0, str(SCRIPT.parent))
import ccvideo  # noqa: E402


def plan(n=27, **kw):
    slides = [{"role": "hero", "title": "France", "subtitle": "FRANCE", "query": "x"}]
    slides += [{"title": "S%d" % i, "query": "q"} for i in range(n - 3)]
    slides += [{"role": "closer", "title": "Voici", "query": "q"}, {"role": "final", "title": "France", "query": "q"}]
    p = {"place": "France", "size": "1920x1080", "slides": slides}
    p.update(kw)
    return p


class PlanTests(unittest.TestCase):
    def test_valid_plan_has_no_errors(self):
        self.assertEqual(ccvideo.validate_plan(plan()), [])

    def test_reports_each_problem(self):
        p = plan(6)
        p["size"] = "big"
        p["slides"][1]["layout"] = "diagonal"
        p["slides"][2]["source"] = "stock"
        del p["slides"][3]["query"]
        errs = ccvideo.validate_plan(p)
        self.assertTrue(any("size" in e for e in errs))
        self.assertTrue(any("layout" in e for e in errs))
        self.assertTrue(any("source" in e for e in errs))
        self.assertTrue(any("needs 'query'" in e for e in errs))

    def test_default_timing_is_about_20s_and_ramps_down(self):
        d = ccvideo.durations(plan(27))
        self.assertAlmostEqual(sum(d), 20.06, delta=0.2)
        scenes = d[1:-2]
        self.assertEqual(scenes, sorted(scenes, reverse=True))
        self.assertEqual((d[0], d[-2], d[-1]), (1.6, 1.1, 2.6))

    def test_timing_override(self):
        d = ccvideo.durations(plan(10, timing={"final": 3.0}))
        self.assertEqual(d[-1], 3.0)

    def test_length_scales_total(self):
        self.assertAlmostEqual(sum(ccvideo.durations(plan(27, length=30))), 30.0, delta=0.05)

    def test_bad_timing_and_length_are_reported(self):
        errs = ccvideo.validate_plan(plan(6, timing={"middle": 1}, length=-2))
        self.assertTrue(any("timing.middle" in e for e in errs))
        self.assertTrue(any("'length'" in e for e in errs))

    def test_relative_file_resolves_in_work_dir(self):
        self.assertEqual(ccvideo.resolve("/w", "ai/03.png"), "/w/ai/03.png")
        self.assertEqual(ccvideo.resolve("/w", "/abs.png"), "/abs.png")


class LicenseAndTextTests(unittest.TestCase):
    def test_license_filter(self):
        for ok in ("CC0", "Public domain", "CC BY 2.0", "CC BY-SA 4.0", "CC BY-SA 3.0 de"):
            self.assertTrue(ccvideo.license_ok(ok), ok)
        for bad in ("CC BY-NC 2.0", "CC BY-ND 4.0", "GFDL 1.2", "", "CC BY-NC-SA 3.0"):
            self.assertFalse(ccvideo.license_ok(bad), bad)

    def test_audio_licence_excludes_share_alike(self):
        self.assertTrue(ccvideo.license_ok("Public domain", audio=True))
        self.assertTrue(ccvideo.license_ok("CC BY 3.0", audio=True))
        self.assertFalse(ccvideo.license_ok("CC BY-SA 4.0", audio=True))

    def test_text_colour_by_luminance(self):
        self.assertTrue(ccvideo.text_is_dark([0.93, 0.93, 0.94]))   # pale overcast sky
        self.assertFalse(ccvideo.text_is_dark([0.25, 0.45, 0.80]))  # mid blue sky
        self.assertFalse(ccvideo.text_is_dark([0.05, 0.05, 0.08]))  # night

    def test_thumb_url_never_returns_the_original(self):
        u = "https://upload.wikimedia.org/wikipedia/commons/a/ab/F%C3%A9e.jpg?utm_source=x"
        self.assertEqual(ccvideo.thumb_url(u, 500, 4000),
                         "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/F%C3%A9e.jpg/500px-F%C3%A9e.jpg")
        self.assertIn("/1280px-", ccvideo.thumb_url(u, 1920, 1500))  # never upscale past the original

    def test_transcoded_mp3(self):
        u = "https://upload.wikimedia.org/wikipedia/commons/7/7d/Galop.ogg"
        self.assertEqual(ccvideo.transcoded_mp3(u), "https://upload.wikimedia.org/wikipedia/commons/transcoded/7/7d/Galop.ogg/Galop.ogg.mp3")


class MusicStartTests(unittest.TestCase):
    def test_picks_onset_before_loud_section(self):
        prof = [-40.0] * 50 + [-30.0] * 50 + [-45.0] * 3 + [-18.0] * 250 + [-40.0] * 20
        start, onset = ccvideo.pick_start(prof, 20.0)
        self.assertTrue(onset)
        self.assertAlmostEqual(start, 10.27, delta=0.15)

    def test_no_onset_falls_back_to_loudest_window(self):
        prof = [-40.0 + i * 0.1 for i in range(350)]  # slow crescendo, no jump
        start, onset = ccvideo.pick_start(prof, 20.0)
        self.assertFalse(onset)
        self.assertGreaterEqual(start, 14.0)


class CliErrorTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT)] + list(args), capture_output=True, text=True)

    def test_missing_plan_explains_fix(self):
        d = tempfile.mkdtemp()
        r = self.run_cli("check-plan", d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no plan", r.stderr)
        self.assertIn("Fix:", r.stderr)
        shutil.rmtree(d)

    def test_bad_pick_spec(self):
        d = tempfile.mkdtemp()
        Path(d, "plan.json").write_text(json.dumps(plan(6)))
        r = self.run_cli("pick", d, "3-2")
        self.assertEqual(r.returncode, 2)
        self.assertIn("NN=K", r.stderr)
        shutil.rmtree(d)

    def test_failed_render_leaves_no_scratch_and_keeps_user_folders(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        Path(d, "plan.json").write_text(json.dumps(plan(6)))
        for name in ("seg", "check"):
            Path(d, name).mkdir()
            Path(d, name, "mine.txt").write_text("user file")
        r = self.run_cli("render", d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing frames for slide 00", r.stderr)
        self.assertEqual(sorted(os.listdir(d)), ["check", "plan.json", "seg"])
        for name in ("seg", "check"):
            self.assertEqual(Path(d, name, "mine.txt").read_text(), "user file")


@unittest.skipUnless(os.name == "posix", "POSIX signals")
class RenderSignalTests(unittest.TestCase):
    """A real render, stopped while a stub ffmpeg runs."""

    def start(self, prefix=()):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        work, stubs = Path(d, "work"), Path(d, "bin")
        (work / "frames").mkdir(parents=True)
        stubs.mkdir()
        (work / "plan.json").write_text(json.dumps(plan(6)))
        for name in ("00_base.png", "00_txt.png"):
            (work / "frames" / name).write_text("")
        stub = stubs / "ffmpeg"
        stub.write_text('#!/bin/sh\necho $$ > "$STUB_PID.new"; mv "$STUB_PID.new" "$STUB_PID"\nexec sleep 30\n')
        stub.chmod(0o755)
        env = dict(os.environ, PATH="%s%s%s" % (stubs, os.pathsep, os.environ["PATH"]), STUB_PID=str(Path(d, "pid")))
        p = subprocess.Popen(list(prefix) + [sys.executable, str(SCRIPT), "render", str(work)], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.poll() is None and p.kill(), p.communicate()))
        self.wait_for(lambda: Path(d, "pid").exists())
        self.assertTrue(list(work.glob("ccvideo-render.*")))
        return p, work, int(Path(d, "pid").read_text())

    def wait_for(self, ready, seconds=20):
        end = time.monotonic() + seconds
        while not ready():
            self.assertLess(time.monotonic(), end, "timed out")
            time.sleep(0.02)

    def check_stopped(self, p, work, ffmpeg, sig):
        self.assertIn("stopped by signal %d" % sig, p.communicate(timeout=20)[1])
        self.assertEqual(p.returncode, 128 + sig)
        self.assertEqual(sorted(os.listdir(work)), ["frames", "plan.json"])
        with self.assertRaises(ProcessLookupError):
            os.kill(ffmpeg, 0)

    def test_stop_signals_leave_no_scratch_and_no_ffmpeg(self):
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(sig=sig):
                p, work, ffmpeg = self.start()
                p.send_signal(sig)
                self.check_stopped(p, work, ffmpeg, sig)

    def test_nohup_render_survives_a_closed_terminal(self):
        p, work, ffmpeg = self.start(["/bin/sh", "-c", 'trap "" HUP; exec "$@"', "sh"])
        p.send_signal(signal.SIGHUP)
        time.sleep(0.5)
        self.assertIsNone(p.poll())
        p.send_signal(signal.SIGTERM)
        self.check_stopped(p, work, ffmpeg, signal.SIGTERM)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("magick") and ccvideo.find_font(ccvideo.TITLE_FONTS)
                     and ccvideo.find_font(ccvideo.SUB_FONTS), "needs ffmpeg, magick and fonts")
class RenderSmokeTest(unittest.TestCase):
    def test_file_slides_render_to_video(self):
        self.render_case("320x180")

    def test_vertical_long_title_fits(self):
        d = self.render_case("180x320", title="Mosteiro dos Jerónimos de Belém")
        self.assertTrue(os.path.exists(os.path.join(d, "check.jpg")))

    def render_case(self, size, title="Côte %d"):
        d = tempfile.mkdtemp()
        slides = []
        colours = ["skyblue", "orange", "seagreen", "khaki", "midnightblue", "black"]
        roles = ["hero", "scene", "scene", "scene", "closer", "final"]
        for i, c in enumerate(colours):
            img = os.path.join(d, "in%d.png" % i)
            subprocess.run(["magick", "-size", "640x420", "gradient:white-" + c, img], check=True)
            slides.append({"role": roles[i], "title": (title % i) if "%d" in title else title, "subtitle": "SLIDE", "source": "file", "file": img,
                           "layout": ["band", "band", "full", "band", "full", "fit"][i],
                           "credit": {"work": "test", "author": "me", "license": "CC0", "url": ""}})
        Path(d, "plan.json").write_text(json.dumps({"place": "Test", "size": size, "slides": slides}, ensure_ascii=False))
        for cmd in (["fetch", d], ["compose", d], ["render", d, "--preset", "ultrafast"]):
            r = subprocess.run([sys.executable, str(SCRIPT)] + cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(d, "video.mp4")],
                             capture_output=True, text=True).stdout
        self.assertAlmostEqual(float(out), sum(ccvideo.durations(json.loads(Path(d, "plan.json").read_text()))), delta=0.15)
        self.assertIn("CC0", Path(d, "CREDITS.txt").read_text())
        inputs = ["in%d.png" % i for i in range(len(colours))]
        self.assertEqual(sorted(os.listdir(d)), sorted(inputs + ["CREDITS.txt", "check.jpg", "frames", "plan.json", "src", "video.mp4"]))
        self.addCleanup(shutil.rmtree, d, True)
        return d


if __name__ == "__main__":
    unittest.main()
