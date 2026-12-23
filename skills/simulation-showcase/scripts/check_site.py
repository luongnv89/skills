#!/usr/bin/env python3
"""Static checks for a site built by simulation-showcase. Standard library only.

Usage: python3 check_site.py <site folder>

Prints one PASS, WARN or FAIL line per check. Exits 1 when a check fails, 2 when
the folder has no index.html. It reads files only: no network, no writes.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

BEATS = ["problem", "start", "use", "solved"]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# What may sit beside <main>, also inside a framework's wrapper element.
BESIDE = {"header", "footer", "script", "style", "link", "noscript", "template"}
CONTROLS = {"a", "button", "input", "select", "textarea", "details"}
# Sentences an earlier version of the site may hold that a script makes false.
NO_SCRIPT = re.compile(r"\b(?:no|without|zero|any) (?:scripts?|javascript|js)\b|\bscript-free\b", re.I)


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children, self.text = [], ""

    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def walk(self):
        for child in self.children:
            yield child
            yield from child.walk()

    def all_text(self):
        return " ".join([self.text] + [c.all_text() for c in self.children if c.tag not in ("script", "style")])


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.root = self.current = Node("#root", {}, None)
        self.feed(path.read_text(encoding="utf-8"))
        self.nodes = list(self.root.walk())
        self.ids = [n.attrs["id"] for n in self.nodes if n.attrs.get("id")]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.current)
        self.current.children.append(node)
        if tag not in VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, dict(attrs), self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node.parent and node.tag != tag:
            node = node.parent
        if node.parent:
            self.current = node.parent

    def handle_data(self, data):
        self.current.text += data

    def find(self, tag=None, cls=None):
        return [n for n in self.nodes if (tag is None or n.tag == tag) and (cls is None or cls in n.classes)]


class Report:
    def __init__(self):
        self.lines = []

    def check(self, name, problems, level="FAIL"):
        self.lines.append((level, name, "; ".join(problems)) if problems else ("PASS", name, ""))

    @property
    def failed(self):
        return any(level == "FAIL" for level, _, _ in self.lines)


def check_home(home, report):
    mains = home.find("main", "showcase")
    if len(mains) != 1:
        report.check("home has one simulation", ["index.html needs one <main class=\"showcase\">"])
        return
    main = mains[0]

    allowed = {"h1": "h1", "stage": "stage", "steps": "steps", "start": "start"}
    kinds, extra = [], []
    for child in main.children:
        kind = "h1" if child.tag == "h1" else next((c for c in child.classes if c in allowed), None)
        if kind and kind not in kinds:
            kinds.append(kind)
        else:
            extra.append("move <%s class=\"%s\"> to another page" % (child.tag, " ".join(child.classes)))
    inner = main
    while inner.tag != "body" and inner.parent:
        for node in inner.parent.children:
            if node is not inner and node.tag not in BESIDE and "skip" not in node.classes:
                extra.append("move <%s class=\"%s\"> to another page" % (node.tag, " ".join(node.classes)))
        inner = inner.parent
    for area in home.find("header") + home.find("footer"):
        content = [n.tag for n in area.walk() if n.tag in HEADINGS | {"section", "article", "form", "blockquote"}]
        if content:
            extra.append("<%s> holds content: %s" % (area.tag, ", ".join(content)))
    for start in home.find(cls="start"):
        inside = list(start.walk())
        links = [n for n in inside if n.tag == "a"]
        commands = [n for n in inside if "command" in n.classes]
        if not links and not commands:
            extra.append("the action needs an install command or a link")
        if len(links) > 1 or len(commands) > 1 or any(n.tag == "button" and "copy" not in n.classes for n in inside):
            extra.append("keep one action: one command, one link, or a command and the link to its next step")
        if any(n.tag in HEADINGS | {"section", "blockquote", "ul", "ol", "img", "form"} for n in inside):
            extra.append("the action holds more than an action")
    extra += ["missing: %s" % k for k in allowed if k not in kinds]
    report.check("home holds only headline, stage, steps and one action", extra)

    problems = []
    mode = main.attrs.get("data-mode")
    if mode not in ("log", "scenes"):
        problems.append("data-mode is %r, use log or scenes" % mode)
    scenes = home.find(cls="scene")
    beats = []
    for scene in scenes:
        beat = scene.attrs.get("data-beat")
        if not beats or beats[-1] != beat:
            beats.append(beat)
        if not any("cue" in n.classes for n in scene.walk()):
            problems.append("scene #%s has no cue" % scene.attrs.get("id"))
    if beats != BEATS:
        problems.append("beats are %s, expected %s" % (beats, BEATS))
    report.check("story runs problem, start, use, solved", problems)

    problems = []
    first = {}
    for scene in scenes:
        first.setdefault(scene.attrs.get("data-beat"), "#%s" % scene.attrs.get("id"))
    lists = home.find(cls="steps")
    targets = [n.attrs.get("href") for n in lists[0].walk() if n.tag == "a"] if lists else []
    if targets != [first.get(b) for b in BEATS]:
        problems.append("step links are %s, expected the first scene of each beat %s"
                        % (targets, [first.get(b) for b in BEATS]))
    report.check("each step opens its beat", problems)

    problems = []
    for scene in scenes:
        cues = [n for n in scene.walk() if "cue" in n.classes]
        order = {n.attrs.get("id"): i for i, n in enumerate(cues) if n.attrs.get("id")}
        for i, cue in enumerate(cues):
            until = cue.attrs.get("data-until")
            if until is not None and order.get(until, -1) <= i:
                problems.append("data-until=\"%s\" names no later cue in its scene" % until)
            if not re.fullmatch(r"\d*", cue.attrs.get("data-wait") or ""):
                problems.append("data-wait=\"%s\" is not a number of ms" % cue.attrs["data-wait"])
            if any(n is not cue and "cue" in n.classes for n in cue.walk()):
                problems.append("a cue holds another cue")
    for typed in home.find(cls="typed"):
        if typed.children:
            problems.append("a .typed element holds markup; it must be plain text")
    report.check("cues are playable", problems)

    labels = home.find(cls="stage-label")
    ok = labels and labels[0].all_text().strip().lower().startswith("simulated")
    report.check("stage is labelled as simulated", [] if ok else ["add a .stage-label that starts with Simulated"])

    screens = home.find(cls="stage-screen")
    found = [n.tag for s in screens for n in s.walk() if n.tag in CONTROLS]
    report.check("simulated controls are not real controls",
                 ["use <span> or <div> for: %s" % ", ".join(found)] if found else [])

    heads = home.find("head")
    scripts = [n for n in home.find("script") if (n.attrs.get("src") or "").split("?")[0].endswith("showcase.js")]
    problems = []
    if len(scripts) != 1:
        problems.append("load showcase.js once")
    else:
        attrs = scripts[0].attrs
        if not heads or scripts[0] not in heads[0].children:
            problems.append("load showcase.js in <head>")
        if "defer" in attrs or "async" in attrs or attrs.get("type") == "module":
            problems.append("remove defer, async and type=module: the finished story would flash")
    for meta in home.find("meta"):
        if (meta.attrs.get("http-equiv") or "").lower() == "content-security-policy":
            policy = {p.split()[0]: p.split()[1:] for p in (meta.attrs.get("content") or "").split(";") if p.split()}
            sources = policy.get("script-src", policy.get("default-src"))
            if sources is not None and "'self'" not in sources:
                problems.append("the Content-Security-Policy blocks showcase.js")
    report.check("player loads before the first paint", problems)


def locate(root, page, path):
    """The file a local URL opens: /x starts at the site root, and /docs may be docs.html."""
    if not path:
        return page
    target = (root / path.lstrip("/") if path.startswith("/") else page.parent / path).resolve()
    if target.is_dir():
        return target / "index.html"
    clean = target.with_name(target.name + ".html")
    return clean if not target.exists() and clean.is_file() else target


def check_links(root, pages, report):
    broken, targets = [], {}
    for name, page in pages.items():
        targets[name] = set()
        for node in page.nodes:
            for attr in ("href", "src"):
                url = node.attrs.get(attr)
                if url is None:
                    continue
                parts = urlsplit(url)
                if parts.scheme or parts.netloc:
                    continue
                target = locate(root, page.path, unquote(parts.path))
                if not target.is_relative_to(root):
                    broken.append("%s: %s leaves the site folder" % (name, url))
                elif not target.is_file():
                    broken.append("%s: %s does not exist" % (name, url))
                else:
                    key = target.relative_to(root).as_posix()
                    if key in pages:
                        targets[name].add(key)
                        if parts.fragment and unquote(parts.fragment) not in pages[key].ids:
                            broken.append("%s: %s has no such id" % (name, url))
                if url == "#":
                    broken.append("%s: a link goes nowhere (#)" % name)
    report.check("local links and anchors resolve", broken)

    reached, todo = {"index.html"}, ["index.html"]
    while todo:
        new = targets[todo.pop()] - reached
        reached |= new
        todo += new
    # 404.html is served by the host, never linked.
    orphans = sorted(set(pages) - reached - {"404.html"})
    report.check("every page is reachable from home", ["no link leads to %s" % n for n in orphans])
    if len(pages) == 1:
        report.check("content lives on other pages", ["index.html is the only page"])


def check_pages(pages, report):
    problems, stale, markers = [], [], []
    for name, page in pages.items():
        source = page.path.read_text(encoding="utf-8")
        if re.search(r"\{\{[A-Z_]+\}\}", source):
            problems.append("%s: unfilled {{PLACEHOLDER}}" % name)
        if len(page.find("h1")) != 1:
            problems.append("%s: needs one h1" % name)
        titles = page.find("title")
        if not titles or not titles[0].all_text().strip():
            problems.append("%s: needs a title" % name)
        doubles = sorted({i for i in page.ids if page.ids.count(i) > 1})
        if doubles:
            problems.append("%s: repeated id %s" % (name, ", ".join(doubles)))
        problems += ["%s: image %s has no alt" % (name, n.attrs.get("src")) for n in page.find("img") if "alt" not in n.attrs]
        text = " ".join(page.root.all_text().split())
        stale += ["%s says \"%s\"" % (name, m.group(0)) for m in NO_SCRIPT.finditer(text)]
        count = text.count("[proof needed")
        if count:
            markers.append("%s: %d" % (name, count))
    report.check("pages are complete", problems)
    report.check("no claim that the site has no script", stale, "WARN")
    report.check("no [proof needed] marker left", markers, "WARN")


def check(folder):
    root = Path(folder).resolve()
    pages = {p.relative_to(root).as_posix(): Page(p) for p in sorted(root.rglob("*.html"))}
    report = Report()
    check_home(pages["index.html"], report)
    check_links(root, pages, report)
    check_pages(pages, report)
    return report


def main(argv):
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if len(argv) == 2 else 2
    if not (Path(argv[1]) / "index.html").is_file():
        print("Error: no index.html in %s. Pass the site folder." % argv[1], file=sys.stderr)
        return 2
    report = check(argv[1])
    for level, name, detail in report.lines:
        print("%s  %s%s" % (level, name, ": " + detail if detail else ""))
    print("Result: %s" % ("FAIL" if report.failed else "PASS"))
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
