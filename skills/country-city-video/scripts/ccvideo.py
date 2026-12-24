#!/usr/bin/env python3
"""ccvideo.py - build a ~20 s photo montage of a country or city.

Subcommands (run with -h for options):
  preflight                 check ffmpeg, ImageMagick, fonts and network
  check-plan DIR            validate DIR/plan.json and print the timing
  search DIR                find Wikimedia Commons candidates for each commons slide
  pick DIR NN=K ...         choose candidate K for slide NN
  fetch DIR                 download picked photos and write CREDITS.txt
  compose DIR               build title-card frames and frames/overview.jpg
  render DIR                render video.mp4 (silent) and check.jpg
  music-search QUERY        list public-domain / CC0 / CC BY audio on Commons
  music DIR --track T       mux a music excerpt into video_<label>.mp4

Needs Python 3.9+, ffmpeg and ImageMagick 7 (magick). Stdlib only.
"""
import argparse
import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "country-city-video/1.0 (https://github.com/luongnv89/skills; montage builder) python-urllib"
THUMB_STEPS = (330, 500, 960, 1280, 1920)
BAD_LICENSE = re.compile(r"\b(nc|nd)\b|gfdl|fair use|non-commercial|no deriv", re.I)
TITLE_FONTS = ["Didot", "Bodoni 72", "Playfair Display", "Cormorant Garamond", "Noto Serif", "DejaVu Serif", "Liberation Serif", "Times New Roman"]
SUB_FONTS = ["DIN Condensed", "Oswald", "Bebas Neue", "Roboto Condensed", "DejaVu Sans Condensed", "Arial Narrow", "Helvetica"]
MAC_FONT_FILES = {"Didot": "/System/Library/Fonts/Supplemental/Didot.ttc",
                  "Bodoni 72": "/System/Library/Fonts/Supplemental/Bodoni 72.ttc",
                  "DIN Condensed": "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",
                  "Helvetica": "/System/Library/Fonts/Helvetica.ttc"}

STOP_SIGNALS = [getattr(signal, s) for s in ("SIGTERM", "SIGHUP") if hasattr(signal, s)]


def die(msg, fix=None):
    print("Error: " + msg, file=sys.stderr)
    if fix:
        print("Fix: " + fix, file=sys.stderr)
    sys.exit(2)


def run(cmd, quiet=True):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        die("command failed (exit %d): %s\n%s" % (p.returncode, " ".join(cmd[:6]) + " ...", (p.stderr or p.stdout)[-1500:]),
            "read the tool output above; a missing font or a corrupt image is the usual cause")
    return p.stdout


def have(tool):
    return shutil.which(tool) is not None


# ---------- plan ----------

def plan_path(d):
    return os.path.join(d, "plan.json")


def load_plan(d):
    p = plan_path(d)
    if not os.path.exists(p):
        die("no plan at %s" % p, "write plan.json first (schema: references/plan-schema.md)")
    try:
        with open(p, encoding="utf-8") as f:
            plan = json.load(f)
    except json.JSONDecodeError as e:
        die("plan.json is not valid JSON: %s" % e, "fix the JSON syntax at the reported line")
    errs = validate_plan(plan)
    if errs:
        die("plan.json has %d problem(s):\n  - %s" % (len(errs), "\n  - ".join(errs)), "edit plan.json, then rerun")
    return plan


def save_plan(d, plan):
    with open(plan_path(d), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)


def size_of(plan):
    m = re.fullmatch(r"(\d+)x(\d+)", str(plan.get("size", "1920x1080")))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def validate_plan(plan):
    errs = []
    if not plan.get("place"):
        errs.append("missing 'place'")
    w, h = size_of(plan)
    if not w:
        errs.append("'size' must look like 1920x1080")
    for key in ("fps", "length"):
        if key in plan and not (isinstance(plan[key], (int, float)) and plan[key] > 0):
            errs.append("'%s' must be a positive number" % key)
    for key, val in (plan.get("timing") or {}).items():
        if key not in ("hero", "start", "end", "closer", "final") or not isinstance(val, (int, float)) or val <= 0:
            errs.append("timing.%s must be one of hero/start/end/closer/final with a positive number" % key)
    slides = plan.get("slides") or []
    if len(slides) < 5:
        errs.append("need at least 5 slides, found %d" % len(slides))
    for i, s in enumerate(slides):
        tag = "slide %d" % i
        if not s.get("title"):
            errs.append(tag + ": missing title")
        if s.get("role", "scene") not in ("hero", "scene", "closer", "final"):
            errs.append(tag + ": role must be hero, scene, closer or final")
        if s.get("source", "commons") not in ("commons", "ai", "file"):
            errs.append(tag + ": source must be commons, ai or file")
        if s.get("source", "commons") == "commons" and not (s.get("query") or s.get("pick")):
            errs.append(tag + ": a commons slide needs 'query'")
        if s.get("layout", "band") not in ("band", "full", "fit"):
            errs.append(tag + ": layout must be band, full or fit")
        if s.get("text", "auto") not in ("auto", "dark", "light"):
            errs.append(tag + ": text must be auto, dark or light")
        if s.get("gravity", "north") not in ("north", "center", "south"):
            errs.append(tag + ": gravity must be north, center or south")
    return errs


def durations(plan):
    """Seconds per slide: hero 1.6, scenes ramp start->end, closer 1.1, final 2.6 (overridable via timing),
    then scaled so the total equals plan.length when it is set."""
    t = {"hero": 1.6, "start": 0.85, "end": 0.38, "closer": 1.1, "final": 2.6}
    t.update(plan.get("timing") or {})
    slides = plan["slides"]
    scenes = [i for i, s in enumerate(slides) if s.get("role", "scene") == "scene"]
    out = []
    for i, s in enumerate(slides):
        r = s.get("role", "scene")
        if r == "scene":
            k = scenes.index(i)
            frac = k / (len(scenes) - 1) if len(scenes) > 1 else 0
            out.append(t["start"] - (t["start"] - t["end"]) * frac)
        else:
            out.append(float(t[r]))
    if plan.get("length"):
        f = float(plan["length"]) / sum(out)
        out = [x * f for x in out]
    return [round(x, 3) for x in out]


def sid(i):
    return "%02d" % i


def resolve(d, path):
    return path if not path or os.path.isabs(path) else os.path.join(d, path)


def is_vertical(plan):
    w, h = size_of(plan)
    return bool(w and h and h > w)


# ---------- network ----------

def http_get(url, binary=False, tries=6):
    """GET with backoff on rate limits; dies with a fix line on anything else."""
    if not url.startswith("https://"):
        die("refusing non-https URL %s" % url[:100], "only https://commons.wikimedia.org and https://upload.wikimedia.org URLs are fetched")
    delay = 5
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if binary:
                return data
            j = json.loads(data.decode("utf-8", "replace"))
            err = j.get("error")
            if not err:
                return j
            last = "API error %s: %s" % (err.get("code"), err.get("info", ""))
            if not re.search(r"busy|ratelimit|maxlag|too many", str(err), re.I):
                die("Commons API refused the request (%s)" % last, "check the query text; rerun after fixing it")
        except urllib.error.HTTPError as e:
            last = "HTTP %d" % e.code
            if e.code not in (429, 500, 502, 503, 504):
                die("Commons returned %s for %s" % (last, url[:100]), "the file may be deleted or the URL malformed; pick another candidate")
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError, ValueError) as e:
            last = str(e)
        if attempt < tries - 1:
            time.sleep(delay)
            delay = min(delay * 2, 60)
    die("Wikimedia kept refusing %s (%s)" % (url[:100], last),
        "wait 2-5 minutes, then rerun the same command; finished work is kept and the run resumes")


def download(url, dest, tries=5):
    """Atomic download: dest only exists if the whole file arrived."""
    data = http_get(url, binary=True, tries=tries)
    if not data:
        die("empty download from %s" % url[:100], "rerun; if it repeats, pick another candidate")
    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)


def clean_url(u):
    return (u or "").split("?", 1)[0]


def thumb_url(orig, width, orig_width=None):
    """Standard-size thumbnail of an upload.wikimedia.org original (never the original itself)."""
    u = clean_url(orig)
    m = re.match(r"(https://upload\.wikimedia\.org/wikipedia/commons)/(?:thumb/)?([0-9a-f]/[0-9a-f]{2})/([^/]+)", u)
    if not m:
        return u
    steps = [w for w in THUMB_STEPS if not orig_width or w <= orig_width] or [THUMB_STEPS[0]]
    w = max([s for s in steps if s <= width] or [steps[0]])
    name = m.group(3)
    suffix = ".jpg" if name.lower().endswith((".tif", ".tiff")) else ""
    return "%s/thumb/%s/%s/%dpx-%s%s" % (m.group(1), m.group(2), name, w, name, suffix)


def transcoded_mp3(orig):
    u = clean_url(orig)
    m = re.match(r"(https://upload\.wikimedia\.org/wikipedia/commons)/([0-9a-f]/[0-9a-f]{2})/([^/]+\.(?:ogg|oga|flac|wav|opus))$", u, re.I)
    return "%s/transcoded/%s/%s/%s.mp3" % (m.group(1), m.group(2), m.group(3), m.group(3)) if m else None


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def license_ok(lic, audio=False):
    """Images: CC0, public domain, CC BY, CC BY-SA. Audio: CC0, public domain, CC BY (no share-alike)."""
    lic = (lic or "").strip().lower()
    if not lic or BAD_LICENSE.search(lic):
        return False
    if audio and "-sa" in lic:
        return False
    return lic.startswith(("cc by", "cc0", "public domain", "pd"))


def commons_search(query, filetype="bitmap", limit=30, qi=False):
    q = query + (" incategory:Quality_images" if qi else "") + " filetype:" + filetype
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6", "gsrlimit": str(limit),
              "gsrsearch": q, "prop": "imageinfo", "iiprop": "url|size|extmetadata"}
    j = http_get(API + "?" + urllib.parse.urlencode(params))
    pages = sorted((j.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata") or {}
        out.append({"title": p["title"], "width": ii.get("width", 0), "height": ii.get("height", 0),
                    "url": clean_url(ii.get("url")), "page": ii.get("descriptionurl"),
                    "duration": ii.get("duration"),
                    "author": strip_html((m.get("Artist") or {}).get("value"))[:120] or "unknown",
                    "license": strip_html((m.get("LicenseShortName") or {}).get("value"))})
    return out


def photo_ok(c, min_side, vertical=False):
    ratio = c["width"] / max(c["height"], 1)
    lo = 0.5 if vertical else 1.25
    return max(c["width"], c["height"]) >= min_side and lo <= ratio <= 2.4 and license_ok(c["license"])


def commons_file(title):
    """Direct lookup of one File: page (no full-text search)."""
    j = http_get(API + "?" + urllib.parse.urlencode({"action": "query", "format": "json", "titles": title, "prop": "imageinfo",
                                                    "iiprop": "url|size|extmetadata"}))
    for p in (j.get("query") or {}).get("pages", {}).values():
        if "imageinfo" not in p:
            return None
        ii = p["imageinfo"][0]
        m = ii.get("extmetadata") or {}
        return {"title": p["title"], "url": clean_url(ii.get("url")), "page": ii.get("descriptionurl"), "duration": ii.get("duration"),
                "width": ii.get("width", 0), "height": ii.get("height", 0),
                "author": strip_html((m.get("Artist") or {}).get("value"))[:120] or "unknown",
                "license": strip_html((m.get("LicenseShortName") or {}).get("value"))}
    return None


# ---------- commands ----------

def find_font(names, override=None):
    if override:
        if os.path.exists(override):
            return override
        die("font file %s does not exist" % override, "set plan.fonts to an existing .ttf/.otf/.ttc path or remove it")
    for n in names:
        if n in MAC_FONT_FILES and os.path.exists(MAC_FONT_FILES[n]):
            return MAC_FONT_FILES[n]
        if have("fc-match"):
            p = subprocess.run(["fc-match", "-f", "%{file}|%{family}", n], capture_output=True, text=True).stdout
            if "|" in p and n.split()[0].lower() in p.split("|", 1)[1].lower():
                return p.split("|", 1)[0]
    return None


def cmd_preflight(a):
    res = {"ffmpeg": have("ffmpeg") and have("ffprobe"), "magick": have("magick"),
           "title_font": find_font(TITLE_FONTS), "subtitle_font": find_font(SUB_FONTS)}
    try:
        req = urllib.request.Request(API + "?action=query&meta=siteinfo&format=json", headers={"User-Agent": UA})
        urllib.request.urlopen(req, timeout=20).read()
        res["commons"] = True
    except (urllib.error.URLError, socket.timeout, OSError):
        res["commons"] = False
    print(json.dumps(res, indent=2))
    missing = [k for k in ("ffmpeg", "magick") if not res[k]]
    if missing:
        die("missing: %s" % ", ".join(missing),
            "install ffmpeg and ImageMagick 7 ('brew install ffmpeg imagemagick'); Debian/Ubuntu apt ships ImageMagick 6 without 'magick', use the AppImage from imagemagick.org")
    if not res["title_font"] or not res["subtitle_font"]:
        die("no usable title or subtitle font found", "install a serif and a condensed sans (e.g. Playfair Display and Oswald); plan.fonts can point to them later")
    if not res["commons"]:
        print("warning: Wikimedia Commons is unreachable; only the AI and file image sources and local music will work", file=sys.stderr)


def cmd_check_plan(a):
    plan = load_plan(a.dir)
    d = durations(plan)
    for i, (s, t) in enumerate(zip(plan["slides"], d)):
        print("%s %-6s %5.2fs  %s / %s  [%s]" % (sid(i), s.get("role", "scene"), t, s["title"], s.get("subtitle", ""), s.get("source", "commons")))
    print("total %.2fs over %d slides" % (sum(d), len(d)))


def parse_only(s):
    if not s:
        return None
    try:
        return {int(x) for x in s.split(",") if x.strip()}
    except ValueError:
        die("--only takes comma-separated slide numbers, got %r" % s, "example: --only 3,12")


def short_name(title, n=26):
    base = re.sub(r"\.\w+$", "", title.replace("File:", ""))
    return base if len(base) <= n else base[:n - 1] + "…"


def cmd_search(a):
    plan = load_plan(a.dir)
    cd = os.path.join(a.dir, "cands")
    os.makedirs(cd, exist_ok=True)
    only = parse_only(a.only)
    vertical = is_vertical(plan)
    shown = []
    for i, s in enumerate(plan["slides"]):
        if s.get("source", "commons") != "commons" or (only is not None and i not in only):
            continue
        if s.get("pick") and only is None:
            continue
        cpath = os.path.join(cd, sid(i) + ".json")
        fresh = a.refresh or only is not None or not os.path.exists(cpath)
        if fresh:
            if not s.get("query"):
                die("slide %s has no query" % sid(i), "add a 'query' to the slide in plan.json")
            found = [c for c in commons_search(s["query"], qi=True) if photo_ok(c, a.min_width, vertical)]
            time.sleep(a.pause)
            if len(found) < a.per:
                seen = {x["title"] for x in found}
                found += [c for c in commons_search(s["query"]) if photo_ok(c, a.min_width, vertical) and c["title"] not in seen]
                time.sleep(a.pause)
            found = found[:a.per]
            for f in os.listdir(cd):
                if re.fullmatch(r"%s_\d+\.jpg" % sid(i), f):
                    os.remove(os.path.join(cd, f))
            with open(cpath, "w", encoding="utf-8") as f:
                json.dump(found, f, ensure_ascii=False, indent=1)
            print("%s %-28s %d candidate(s)" % (sid(i), s["title"][:28], len(found)))
        shown.append(i)
    rows = {}
    for i in shown:
        cands = json.load(open(os.path.join(cd, sid(i) + ".json"), encoding="utf-8"))
        rows[i] = []
        for k, c in enumerate(cands):
            pv = os.path.join(cd, "%s_%d.jpg" % (sid(i), k))
            if not os.path.exists(pv):
                download(thumb_url(c["url"], 500, c.get("width")), pv)
                time.sleep(0.8)
            rows[i].append((k, pv, c["title"]))
    for f in os.listdir(cd):
        if f.startswith("sheet_"):
            os.remove(os.path.join(cd, f))
    font = find_font(SUB_FONTS)
    ids = [i for i in sorted(rows) if rows[i]]
    for n in range(0, len(ids), 5):
        group = ids[n:n + 5]
        args = ["magick", "montage"] + (["-font", font] if font else [])
        for i in group:
            tiles = rows[i] + [(None, None, None)] * (a.per - len(rows[i]))
            for (k, pv, title) in tiles:
                if k is None:
                    args += ["-label", "", "xc:white"]
                else:
                    args += ["-label", "%s=%d  %s" % (sid(i), k, short_name(title)), pv]
        out = os.path.join(cd, "sheet_%s-%s.jpg" % (sid(group[0]), sid(group[-1])))
        run(args + ["-tile", "%dx" % a.per, "-geometry", "300x170+4+4", "-pointsize", "13", "-background", "white", out])
        print("sheet", out)
    empty = [sid(i) for i in shown if not rows.get(i)]
    if empty:
        print("no usable candidates for: %s -> rewrite their query, then: search DIR --only %s" % (", ".join(empty), ",".join(str(int(x)) for x in empty)))


def cmd_pick(a):
    plan = load_plan(a.dir)
    for spec in a.picks:
        m = re.fullmatch(r"(\d+)=(\d+)", spec)
        if not m:
            die("bad pick %r" % spec, "use NN=K, e.g. 03=2 for slide 3, candidate 2 (labels on the sheets)")
        i, k = int(m.group(1)), int(m.group(2))
        cpath = os.path.join(a.dir, "cands", sid(i) + ".json")
        if i >= len(plan["slides"]) or not os.path.exists(cpath):
            die("no candidates for slide %d" % i, "run 'search' first, or check the slide number")
        cands = json.load(open(cpath, encoding="utf-8"))
        if k >= len(cands):
            die("slide %d has only %d candidate(s)" % (i, len(cands)), "pick a label shown on the sheet")
        c = cands[k]
        plan["slides"][i]["pick"] = c
        plan["slides"][i]["credit"] = {"work": c["title"].replace("File:", ""), "author": c["author"], "license": c["license"], "url": c["page"]}
        print("%s <- %s (%s, %s)" % (sid(i), c["title"], c["author"], c["license"]))
    save_plan(a.dir, plan)


def cmd_fetch(a):
    plan = load_plan(a.dir)
    sd = os.path.join(a.dir, "src")
    os.makedirs(sd, exist_ok=True)
    missing = []
    for i, s in enumerate(plan["slides"]):
        src = s.get("source", "commons")
        dst, stamp = os.path.join(sd, sid(i) + ".jpg"), os.path.join(sd, sid(i) + ".from")
        origin = (s.get("pick") or {}).get("url") if src == "commons" else resolve(a.dir, s.get("file"))
        if not origin:
            missing.append("%s (no pick)" % sid(i) if src == "commons" else "%s (%s source has no 'file')" % (sid(i), src))
            continue
        if os.path.exists(dst) and os.path.exists(stamp) and open(stamp, encoding="utf-8").read() == origin:
            continue
        if src == "commons":
            download(thumb_url(origin, 1920, s["pick"].get("width")), dst)
            time.sleep(1.2)
        else:
            if not os.path.exists(origin):
                missing.append("%s (file %s not found)" % (sid(i), origin))
                continue
            run(["magick", origin + "[0]", "-quality", "95", dst])
            if not s.get("credit"):
                missing.append("%s (%s source has no credit)" % (sid(i), src))
        with open(stamp, "w", encoding="utf-8") as f:
            f.write(origin)
    write_credits(a.dir, plan)
    if missing:
        die("%d slide(s) not ready: %s" % (len(missing), "; ".join(missing)),
            "pick a candidate, set 'file' (relative to the work dir) and 'credit' for ai/file slides, then rerun fetch")
    print("fetched %d images into %s; credits in CREDITS.txt" % (len(plan["slides"]), sd))


def write_credits(d, plan):
    lines = ["Credits - %s montage" % plan["place"], "", "Images"]
    for i, s in enumerate(plan["slides"]):
        c = s.get("credit") or {}
        lines.append("%s %s - %s - %s - %s%s" % (sid(i), s["title"], c.get("work", "?"), c.get("author", "?"), c.get("license", "?"),
                                                 (" - " + c["url"]) if c.get("url") else ""))
    if any(s.get("source") == "ai" for s in plan["slides"]):
        lines += ["", "Images marked AI-generated were made with an image model, not photographed."]
    if plan.get("music_credits"):
        lines += ["", "Music"]
        for m in plan["music_credits"]:
            lines.append("%s - %s - %s - %s - %s" % (m.get("video"), m.get("work"), m.get("author", "?"), m.get("license"), m.get("url") or ""))
    with open(os.path.join(d, "CREDITS.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def mean_rgb(img, w, h):
    band = "%dx%d+%d+%d" % (int(w * 0.57), int(h * 0.24), int(w * 0.215), int(h * 0.055))
    out = run(["magick", img, "-crop", band, "+repage", "-resize", "1x1!", "-format", "%[fx:r] %[fx:g] %[fx:b]", "info:"])
    return [float(x) for x in out.split()]


def rel_lum(rgb):
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def text_is_dark(rgb):
    """Dark text on pale backgrounds only; mid and deep tones (blue skies, dusk) get white text."""
    return rel_lum(rgb) > 0.40


def fit_pointsize(font, size, text, max_w, kerning=0):
    """Shrink a pointsize until the rendered text fits max_w pixels."""
    if not text:
        return size
    w = int(run(["magick", "-font", font, "-pointsize", str(size), "-kerning", str(kerning), "label:" + text, "-format", "%w", "info:"]))
    return size if w <= max_w else max(8, int(size * max_w / w))


def cmd_compose(a):
    plan = load_plan(a.dir)
    W, H = size_of(plan)
    fr = os.path.join(a.dir, "frames")
    os.makedirs(fr, exist_ok=True)
    fonts = plan.get("fonts") or {}
    tf = find_font(TITLE_FONTS, fonts.get("title"))
    sf = find_font(SUB_FONTS, fonts.get("subtitle"))
    if not tf or not sf:
        die("no title/subtitle font", "run preflight, install a font, or set plan.fonts.title / plan.fonts.subtitle")
    only = parse_only(a.only)
    k = min(W / 1920.0, H / 1080.0)
    for i, s in enumerate(plan["slides"]):
        if only is not None and i not in only:
            continue
        src = os.path.join(a.dir, "src", sid(i) + ".jpg")
        if not os.path.exists(src):
            die("missing %s" % src, "run fetch first (after a new pick, run fetch before compose --only)")
        base, txt = os.path.join(fr, sid(i) + "_base.png"), os.path.join(fr, sid(i) + "_txt.png")
        big = s.get("role") in ("hero", "final")
        layout, grav = s.get("layout", "band"), s.get("gravity", "north")
        if layout == "full":
            run(["magick", src, "-resize", "%dx%d^" % (W, H), "-gravity", grav, "-extent", "%dx%d" % (W, H), base])
        elif layout == "fit":  # whole photo inside 96% x 83% of the frame, edges feathered into near-black (night finales)
            sw, sh = [int(x) for x in run(["magick", "identify", "-format", "%w %h", src + "[0]"]).split()]
            sc = min(W * 0.96 / sw, H * 0.83 / sh)
            fw, fh, m = int(sw * sc), int(sh * sc), int(150 * k)
            fit = os.path.join(fr, sid(i) + "_fit.png")
            run(["magick", src, "-resize", "%dx%d!" % (fw, fh), "(", "-size", "%dx%d" % (fw, fh), "xc:black", "-fill", "white",
                 "-draw", "rectangle %d,%d %d,%d" % (m, int(130 * k), fw - m, fh), "-blur", "0x%d" % max(1, int(70 * k)), ")",
                 "-alpha", "off", "-compose", "CopyOpacity", "-composite", fit])
            run(["magick", "-size", "%dx%d" % (W, H), "xc:#07070a", fit, "-gravity", "south", "-compose", "over", "-composite", base])
        else:  # band: photo pushed down, its top edge extended into a smooth sky band for the title
            shift = int((330 if big else 300) * k)
            feather, ph_h = int(260 * k), H - shift
            ph, bg = os.path.join(fr, sid(i) + "_ph.png"), os.path.join(fr, sid(i) + "_bg.png")
            fit_args = ["-resize", "%dx%d^" % (W, ph_h), "-gravity", grav, "-extent", "%dx%d" % (W, ph_h)]
            run(["magick", src] + fit_args + ["(", "-size", "%dx%d" % (W, feather), "gradient:black-white", "-size", "%dx%d" % (W, ph_h - feather),
                 "xc:white", "-append", ")", "-alpha", "off", "-compose", "CopyOpacity", "-composite", ph])
            run(["magick", src] + fit_args + ["-gravity", "northwest", "-crop", "%dx%d+0+0" % (W, max(int(40 * k), 4)), "+repage",
                 "-resize", "6x1!", "(", "+clone", "-resize", "1x1!", "-resize", "6x1!", ")", "+swap", "-append",
                 "-filter", "Triangle", "-resize", "%dx%d!" % (W, shift + feather), "-blur", "0x%d" % max(1, int(40 * k)),
                 "-gravity", "north", "-background", "none", "-extent", "%dx%d" % (W, H), bg])
            run(["magick", bg, ph, "-gravity", "northwest", "-geometry", "+0+%d" % shift, "-compose", "over", "-composite",
                 "-background", "black", "-flatten", base])
        mode = s.get("text", "auto")
        dark = text_is_dark(mean_rgb(base, W, H)) if mode == "auto" else (mode == "dark")
        col = "#141414" if dark else "#ffffff"
        kern = max(1, int(4 * k))
        ts, ty = (int(120 * k), int(78 * k)) if big else (int(66 * k), int(112 * k))
        ss, sy = (int(27 * k), int(230 * k)) if big else (int(23 * k), int(200 * k))
        ts = fit_pointsize(tf, ts, s["title"], int(W * 0.9))
        ss = fit_pointsize(sf, ss, s.get("subtitle", ""), int(W * 0.9), kern)
        layer = ["-size", "%dx%d" % (W, H), "xc:none", "-gravity", "north", "-fill", col, "-font", tf, "-pointsize", str(ts),
                 "-annotate", "+0+%d" % ty, s["title"], "-font", sf, "-pointsize", str(ss), "-kerning", str(kern),
                 "-annotate", "+0+%d" % sy, s.get("subtitle", "")]
        if dark:
            run(["magick"] + layer + [txt])
        else:
            run(["magick"] + layer + ["(", "+clone", "-background", "black", "-shadow", "45x5+0+2", ")", "+swap", "-background", "none",
                                       "-layers", "merge", "+repage", "-gravity", "northwest", "-crop", "%dx%d+0+0" % (W, H), "+repage", txt])
        run(["magick", base, txt, "-composite", "-resize", "480x480", os.path.join(fr, sid(i) + "_thumb.png")])
        print("%s %-26s layout=%s gravity=%s text=%s" % (sid(i), s["title"][:26], layout, grav, "dark" if dark else "light"))
    labelled = []
    for i in range(len(plan["slides"])):
        t = os.path.join(fr, sid(i) + "_thumb.png")
        if os.path.exists(t):
            labelled += ["-label", sid(i), t]
    font = find_font(SUB_FONTS)
    run(["magick", "montage"] + (["-font", font] if font else []) + labelled +
        ["-tile", "5x", "-geometry", "+3+3", "-pointsize", "16", os.path.join(fr, "overview.jpg")])
    print("overview:", os.path.join(fr, "overview.jpg"))


def stop_on_signal(signum, _frame):
    """SIGTERM/SIGHUP (a stopped agent or a closed terminal) exit through cmd_render's cleanup, which a second one must not cut short."""
    for sig in STOP_SIGNALS:
        signal.signal(sig, signal.SIG_IGN)
    print("Error: render stopped by signal %d; cleaning up." % signum, file=sys.stderr)
    sys.exit(128 + signum)


def cmd_render(a):
    plan = load_plan(a.dir)
    for sig in STOP_SIGNALS:
        if signal.getsignal(sig) != signal.SIG_IGN:  # nohup ignores SIGHUP on purpose: the render goes on
            signal.signal(sig, stop_on_signal)
    # A folder of its own inside the work dir, gone on every exit: the user may have a seg/ or check/ there.
    scratch = tempfile.mkdtemp(prefix="ccvideo-render.", dir=a.dir)
    try:
        render_video(a, plan, scratch)
    finally:
        shutil.rmtree(scratch)


def render_video(a, plan, scratch):
    W, H = size_of(plan)
    fps = int(plan.get("fps", 30))
    d = durations(plan)
    fr, sg, ck = os.path.join(a.dir, "frames"), os.path.join(scratch, "seg"), os.path.join(scratch, "check")
    os.makedirs(sg)
    os.makedirs(ck)
    n = len(plan["slides"])
    frames = [max(1, round(x * fps)) for x in d]
    for i in range(n):
        base, txt = os.path.join(fr, sid(i) + "_base.png"), os.path.join(fr, sid(i) + "_txt.png")
        if not (os.path.exists(base) and os.path.exists(txt)):
            die("missing frames for slide %s" % sid(i), "run compose first")
        rate = 0.025 if plan["slides"][i].get("role") == "final" else 0.05
        fc = ("[0:v]scale=%d:%d,zoompan=z='min(1+%s*on/%d,1.09)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d[b];"
              "[b][1:v]overlay=0:0:format=auto,format=yuv420p[v]") % (W * 2, H * 2, rate, fps, W, H, fps)
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", base, "-loop", "1", "-framerate", str(fps), "-i", txt,
             "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames[i]), "-c:v", "libx264", "-preset", a.preset, "-crf", "17",
             "-r", str(fps), os.path.join(sg, sid(i) + ".mp4")])
    lst = os.path.join(sg, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for i in range(n):
            f.write("file '%s'\n" % os.path.abspath(os.path.join(sg, sid(i) + ".mp4")).replace("'", "'\\''"))
    total = sum(frames) / fps
    out = os.path.join(a.dir, "video.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fade=t=out:st=%.2f:d=0.5" % (total - 0.5),
         "-c:v", "libx264", "-preset", a.preset, "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out])
    tiles, t0 = [], 0.0
    for i in range(n):  # one frame from the middle of every slide, read back from the final video
        mid = t0 + frames[i] / fps / 2
        t0 += frames[i] / fps
        p = os.path.join(ck, sid(i) + ".jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % mid, "-i", out, "-frames:v", "1", "-vf", "scale=320:-2", p])
        tiles += ["-label", sid(i), p]
    font = find_font(SUB_FONTS)
    run(["magick", "montage"] + (["-font", font] if font else []) + tiles +
        ["-tile", "6x", "-geometry", "+2+2", "-pointsize", "14", os.path.join(a.dir, "check.jpg")])
    print("video: %s (%.2fs, %dx%d, %d fps)\ncheck sheet: %s (one labelled frame per slide)" % (out, total, W, H, fps, os.path.join(a.dir, "check.jpg")))


def cmd_music_search(a):
    res = [c for c in commons_search(a.query, filetype="audio", limit=25) if license_ok(c["license"], audio=True) and (c["duration"] or 0) >= 25]
    print(json.dumps([{k: c[k] for k in ("title", "duration", "license", "author", "page")} for c in res[:12]], ensure_ascii=False, indent=1))
    if not res:
        print("no usable audio; try the composer's name or the piece's other title", file=sys.stderr)


def rms_profile(path, start=0.0, length=None, step=0.1):
    sr = 8000
    args = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-t", str(length)] if length else []) + ["-i", path, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    p = subprocess.run(args, capture_output=True)
    if p.returncode != 0:
        die("cannot decode %s" % path, "check the file plays; ffmpeg said: %s" % p.stderr.decode()[-300:])
    raw, n = p.stdout, int(sr * step)
    out = []
    for o in range(0, len(raw) // 2 - n, n):
        chunk = memoryview(raw)[o * 2:(o + n) * 2].cast("h")
        ms = sum(x * x for x in chunk) / n
        out.append(10 * math.log10(ms / 32768.0 ** 2) if ms > 0 else -120.0)
    return out


def pick_start(profile, length, step=0.1, jump=8.0):
    """Return (start, found_onset). Prefer an onset (>= jump dB over the previous 0.3 s) whose following window is loudest;
    without any onset, fall back to the loudest window."""
    win = int(length / step)
    if len(profile) <= win:
        return 0.0, False
    best, best_score, onset = 0.0, -1e9, False
    for i in range(3, len(profile) - win):
        if profile[i] - sum(profile[i - 3:i]) / 3 < jump:
            continue
        seg = profile[i:i + win]
        third = max(1, len(seg) // 3)
        score = sum(seg) / len(seg) + 0.2 * (sum(seg[-third:]) / third - sum(seg[:third]) / third)
        if score > best_score:
            best, best_score, onset = i * step - 0.03, score, True
    if not onset:
        means = [sum(profile[i:i + win]) / win for i in range(0, len(profile) - win, 5)]
        best = means.index(max(means)) * 5 * step
    return max(0.0, round(best, 2)), onset


def cmd_music(a):
    plan = load_plan(a.dir)
    vid = os.path.join(a.dir, "video.mp4")
    if not os.path.exists(vid):
        die("no video.mp4 in %s" % a.dir, "run render first")
    total = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vid]).strip())
    md = os.path.join(a.dir, "music")
    os.makedirs(md, exist_ok=True)
    track = a.track
    if track.startswith("File:"):
        c = commons_file(track)
        if not c:
            die("could not find %s on Commons" % track, "copy the exact 'title' printed by music-search")
        if not license_ok(c["license"], audio=True):
            die("%s is licensed %r; music must be public domain, CC0 or CC BY" % (track, c["license"]), "choose another recording")
        local = os.path.join(md, re.sub(r"[^\w.-]", "_", track[5:]))
        mp3 = transcoded_mp3(c["url"])
        if mp3 and not os.path.exists(local + ".mp3"):
            try:
                download(mp3, local + ".mp3", tries=3)
            except SystemExit:
                pass
        if os.path.exists(local + ".mp3"):
            local += ".mp3"
        elif not os.path.exists(local):
            download(c["url"], local)
        track = local
        credit = {"work": c["title"][5:], "author": c["author"] + " (as listed on Commons)", "license": c["license"], "url": c["page"]}
    elif os.path.exists(track):
        credit = {"work": os.path.basename(track), "author": a.author or "?", "license": a.license or "user-supplied", "url": ""}
    else:
        die("track %s not found" % track, "pass a local audio file or a Commons title starting with File:")
    track_len = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", track]).strip())
    if track_len < total:
        die("track is %.1fs, shorter than the %.1fs video" % (track_len, total), "choose a longer recording")
    if a.start == "auto":
        start, onset = pick_start(rms_profile(track), total)
        if not onset:
            print("warning: no clear musical onset found; using the loudest %.0fs window" % total, file=sys.stderr)
    else:
        try:
            start = float(a.start)
        except ValueError:
            die("--start must be seconds or 'auto', got %r" % a.start, "example: --start 27.4")
        if start < 0 or start + total > track_len:
            die("--start %.2f leaves less than %.1fs of a %.1fs track" % (start, total, track_len), "use a start of at most %.2f" % (track_len - total))
    label = re.sub(r"[^\w-]", "-", a.label)
    out = os.path.join(a.dir, "video_%s.mp4" % label)
    af = "afade=t=in:st=0:d=0.05,afade=t=out:st=%.2f:d=1.6,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" % (total - 1.6)
    run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-ss", str(start), "-t", "%.3f" % total, "-i", track, "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    credit["video"] = os.path.basename(out)
    plan["music_credits"] = [m for m in plan.get("music_credits", []) if m.get("video") != credit["video"]] + [credit]
    save_plan(a.dir, plan)
    write_credits(a.dir, plan)
    print("music video: %s (excerpt starts at %.2fs of %s)" % (out, start, os.path.basename(track)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("preflight").set_defaults(fn=cmd_preflight)
    for name, fn in (("check-plan", cmd_check_plan), ("fetch", cmd_fetch)):
        p = sp.add_parser(name)
        p.add_argument("dir")
        p.set_defaults(fn=fn)
    p = sp.add_parser("search")
    p.add_argument("dir")
    p.add_argument("--only", help="comma-separated slide numbers to re-search (also for slides already picked)")
    p.add_argument("--per", type=int, default=6, help="candidates per slide (default 6)")
    p.add_argument("--min-width", type=int, default=1800, help="minimum long side in pixels")
    p.add_argument("--pause", type=float, default=2.5, help="seconds between API calls (Commons rate-limits hard)")
    p.add_argument("--refresh", action="store_true", help="re-query every unpicked slide")
    p.set_defaults(fn=cmd_search)
    p = sp.add_parser("pick")
    p.add_argument("dir")
    p.add_argument("picks", nargs="+")
    p.set_defaults(fn=cmd_pick)
    p = sp.add_parser("compose")
    p.add_argument("dir")
    p.add_argument("--only")
    p.set_defaults(fn=cmd_compose)
    p = sp.add_parser("render")
    p.add_argument("dir")
    p.add_argument("--preset", default="medium")
    p.set_defaults(fn=cmd_render)
    p = sp.add_parser("music-search")
    p.add_argument("query")
    p.set_defaults(fn=cmd_music_search)
    p = sp.add_parser("music")
    p.add_argument("dir")
    p.add_argument("--track", required=True, help="local audio file or Commons title (File:...)")
    p.add_argument("--start", default="auto", help="excerpt start in seconds, or auto")
    p.add_argument("--label", default="music")
    p.add_argument("--license", help="licence of a local track, for CREDITS.txt")
    p.add_argument("--author", help="author/performer of a local track, for CREDITS.txt")
    p.set_defaults(fn=cmd_music)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
