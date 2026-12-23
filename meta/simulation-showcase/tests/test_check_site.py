"""Tests for skills/simulation-showcase/scripts/check_site.py and the shipped templates."""
import contextlib
import importlib.util
import io
import re
import shutil
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[3] / "skills" / "simulation-showcase"
spec = importlib.util.spec_from_file_location("check_site", SKILL / "scripts" / "check_site.py")
check_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_site)


def fill(name):
    text = (SKILL / "assets" / name).read_text(encoding="utf-8")
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: m.group(1).lower(), text)


class CheckSite(unittest.TestCase):
    """A site made from the shipped templates passes; each test breaks one thing."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        assets = self.root / "assets"
        assets.mkdir()
        for name in ("showcase.js", "showcase.css"):
            shutil.copy(SKILL / "assets" / name, assets / name)
        (self.root / "index.html").write_text(fill("home.html"), encoding="utf-8")
        for name in ("how-it-works", "docs", "changelog", "contact", "privacy"):
            (self.root / (name + ".html")).write_text(fill("page.html"), encoding="utf-8")

    def change(self, old, new, page="index.html"):
        path = self.root / page
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def levels(self):
        return {name: (level, detail) for level, name, detail in check_site.check(self.root).lines}

    def assert_only(self, name, level="FAIL", detail=""):
        found = {n: v for n, v in self.levels().items() if v[0] != "PASS"}
        self.assertEqual(list(found), [name], found)
        self.assertEqual(found[name][0], level)
        self.assertIn(detail, found[name][1])

    def assert_all_pass(self):
        self.assertEqual({v[0] for v in self.levels().values()}, {"PASS"}, self.levels())

    def test_templates_pass(self):
        self.assert_all_pass()

    def test_unfilled_placeholder(self):
        self.change("<h1>outcome_headline", "<h1>{{OUTCOME_HEADLINE}}")
        self.assert_only("pages are complete", detail="PLACEHOLDER")

    def test_extra_home_section(self):
        self.change("</main>", '<section class="features"><p>More</p></section></main>')
        self.assert_only("home holds only headline, stage, steps and one action", detail="features")

    def test_section_outside_main(self):
        self.change("</main>", '</main><section class="faq"><p>More</p></section>')
        self.assert_only("home holds only headline, stage, steps and one action", detail="faq")

    def test_missing_action(self):
        self.change('class="start"', 'class="begin"')
        self.assert_only("home holds only headline, stage, steps and one action", detail="missing: start")

    def test_action_holds_one_action(self):
        name = "home holds only headline, stage, steps and one action"
        self.change('<div class="start">', '<div class="start"><blockquote>Great!</blockquote>')
        self.assert_only(name, detail="more than an action")

    def test_second_action(self):
        self.change('<div class="start">', '<div class="start"><a class="button" href="docs.html">Try it</a>')
        self.assert_only("home holds only headline, stage, steps and one action", detail="keep one action")

    def test_hero_in_header(self):
        self.change("</header>", "<h2>The best tool</h2></header>")
        self.assert_only("home holds only headline, stage, steps and one action", detail="<header> holds content")

    def test_framework_wrapper(self):
        self.change('<a class="skip"', '<div id="app"><a class="skip"')
        self.change("</footer>", "</footer></div>")
        self.assert_all_pass()

    def test_section_inside_framework_wrapper(self):
        self.change('<a class="skip"', '<div id="app"><a class="skip"')
        self.change("</footer>", '</footer><section class="faq"></section></div>')
        self.assert_only("home holds only headline, stage, steps and one action", detail="faq")

    def test_root_and_clean_links(self):
        self.change('href="docs.html">Docs', 'href="/docs">Docs')
        self.change('href="changelog.html"', 'href="/changelog.html"')
        self.assert_all_pass()

    def test_label_cannot_deny(self):
        self.change("Simulated from a real run, shortened", "Not simulated")
        self.assert_only("stage is labelled as simulated")

    def test_beat_order(self):
        self.change('data-beat="problem"', 'data-beat="use"')
        self.assertEqual(self.levels()["story runs problem, start, use, solved"][0], "FAIL")

    def test_two_scenes_in_one_beat(self):
        extra = '<div class="scene" id="step-2b" data-beat="start"><p class="cue">Signed in</p></div>'
        self.change('<div class="scene term" id="step-3"', extra + '<div class="scene term" id="step-3"')
        self.assert_all_pass()

    def test_step_opens_wrong_scene(self):
        self.change('href="#step-2"', 'href="#step-3"')
        self.assert_only("each step opens its beat")

    def test_until_needs_a_later_cue(self):
        self.change('<div class="cue bad"', '<div class="cue bad" data-until="nothing"')
        self.assert_only("cues are playable", detail="nothing")

    def test_typed_is_plain_text(self):
        self.change('<span class="typed">command_that_fails', '<span class="typed"><b>x</b>')
        self.assert_only("cues are playable", detail="plain text")

    def test_label(self):
        self.change("Simulated from a real run, shortened", "Live demo")
        self.assert_only("stage is labelled as simulated")

    def test_real_control_in_stage(self):
        self.change("install_result", "<button>Save</button>")
        self.assert_only("simulated controls are not real controls", detail="button")

    def test_deferred_player(self):
        self.change("<script src", "<script defer src")
        self.assert_only("player loads before the first paint", detail="defer")

    def test_policy_blocks_player(self):
        policy = "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self'; script-src 'none'\">"
        self.change("</head>", policy + "</head>")
        self.assert_only("player loads before the first paint", detail="Content-Security-Policy")

    def test_broken_link_and_anchor(self):
        links = '<p><a href="gone.html">a</a><a href="index.html#faq">b</a><a href="../x">c</a></p>'
        self.change("<p>text</p>", links, "docs.html")
        self.assert_only("local links and anchors resolve", detail="gone.html does not exist")
        detail = self.levels()["local links and anchors resolve"][1]
        self.assertIn("#faq has no such id", detail)
        self.assertIn("leaves the site folder", detail)

    def test_orphan_page(self):
        (self.root / "faq.html").write_text(fill("page.html"), encoding="utf-8")
        self.assert_only("every page is reachable from home", detail="faq.html")

    def test_stale_no_script_claim_warns(self):
        self.change("<p>text</p>", "<p>This site uses no JavaScript.</p>", "privacy.html")
        self.assert_only("no claim that the site has no script", "WARN", "privacy.html")
        self.assertFalse(check_site.check(self.root).failed)

    def test_gap_marker_warns(self):
        self.change("<p>text</p>", "<p>[proof needed: contact channel]</p>", "contact.html")
        self.assert_only("no [proof needed] marker left", "WARN", "contact.html: 1")

    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check_site.main(["check_site.py", str(self.root)]), 0)
            self.assertEqual(check_site.main(["check_site.py", str(self.root / "assets")]), 2)
            self.change("Simulated from", "From")
            self.assertEqual(check_site.main(["check_site.py", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
