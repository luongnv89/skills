#!/usr/bin/env python3
"""marketing-video production kit: free tools only (edge-tts, headless Chrome, ffmpeg).

  python3 mvideo.py preflight                       # what this machine offers, as JSON; caches the Chrome that starts
  python3 mvideo.py context [<repo>]                # read-only: what the product repo holds (store text, screenshots,
                                                    # page source, brand, release, links, earlier runs), as JSON
  python3 mvideo.py init <dir> [--example]          # write a TODO skeleton (five empty beats, one empty section per
                                                    # scene) into <dir>, or with --example the fictional Acme sample,
                                                    # plus a .gitignore for the large files (audio/, out/, voice.wav, work/)
  uv run --with edge-tts python3 mvideo.py voice <dir> [--voice NAME] [--rate +8%]
                                                    # one voice-over per scene, word timings -> timeline.json + voice.wav
  python3 mvideo.py voice <dir> --silent            # no voice: scene lengths come from "min" only, no captions
  python3 mvideo.py preview <dir> [--format vertical|landscape|square|all] [--no-guides] [--chrome PATH]
                                                    # no render: one frame per contact-sheet time, safe-zone guides
                                                    # drawn -> out/preview/<format>-sheet.jpg (no voice needed)
  python3 mvideo.py render <dir> [--format vertical|landscape|square|all] [--music FILE] [--chrome PATH]
                                                    # seek scenes.html frame by frame, encode out/<format>.mp4
  python3 mvideo.py x <dir>                         # downscale the cuts to X's 720p limits -> out/x.mp4, out/x-landscape.mp4
  python3 mvideo.py check <dir>                     # probe every out/*.mp4 against the platform presets -> out/report.json
                                                    # and write out/qa/<format>-sheet.jpg (first frame + each scene) for a visual check;
                                                    # warns when scenes.html still holds TODO or the example's Acme
  uv run --with faster-whisper --with 'av>=14,<16' python3 mvideo.py transcribe <dir> [--model NAME] [--threshold 0.15]
                                                    # hear voice.wav back (free, local) and compare it with the vo lines
                                                    # scene by scene -> out/transcript.json; misheard product names first

<dir> holds storyboard.json (the agent writes it) and scenes.html (from assets/template). Nothing is
uploaded or posted: the kit only writes files under <dir>. Exit codes: 0 ok, 1 error (message + "Fix:"),
2 check found a blocking problem (report.json says which), or transcribe flagged a scene (transcript.json).
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import random
import re
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "template"
FORMATS = {"vertical": (1080, 1920), "landscape": (1920, 1080), "square": (1080, 1080)}
# X's help centre caps portrait video at 1200x1900 and landscape at 1920x1200, so X gets a 720p downscale.
X_FORMATS = {"x": ("vertical", 720, 1280), "x-landscape": ("landscape", 1280, 720)}
# Which file goes where, and the longest safe organic length per platform for every account tier
# (references/platforms.md has the sources). A cut longer than a platform's cap is flagged, not trimmed.
PLATFORMS = {
    "vertical": {"TikTok": 180, "Instagram Reels": 180, "Facebook Reels": 90, "YouTube Shorts": 180},
    "landscape": {"YouTube": 900},
    "square": {"Instagram feed": 60},
    "x": {"X": 140},
    "x-landscape": {"X": 140},
}
# Template safe-area margins in px (top, bottom, left, right), the fallback when scenes.html has no plain-px
# --pad-t/--pad-b/--pad-x/--pad-r for the format (references/platforms.md → Safe zone).
SAFE_PADS = {"vertical": (270, 680, 120, 300), "landscape": (90, 130, 140, 140), "square": (90, 170, 90, 90)}
MAX_BYTES, MAX_MBPS = 300 * 1024 * 1024, 25.0  # Instagram's API limits, the strictest of the set
DEFAULT_VOICE = "en-US-AndrewNeural"
VOICE_RE = r"[a-z]{2,}-[A-Z]{2,}-.+Neural"  # edge-tts's own shape: en-US-AndrewNeural, zh-CN-liaoning-XiaobeiNeural
# Fallbacks per locale (a voice is only replaced by another voice of the same language and region).
FALLBACK_VOICES = {
    "en-US": ["en-US-AvaNeural", "en-US-BrianNeural", "en-US-EmmaNeural"],
    "en-GB": ["en-GB-SoniaNeural", "en-GB-RyanNeural"],
    "fr-FR": ["fr-FR-DeniseNeural", "fr-FR-HenriNeural"],
    "vi-VN": ["vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural"],
    "de-DE": ["de-DE-KatjaNeural", "de-DE-ConradNeural"],
    "es-ES": ["es-ES-ElviraNeural", "es-ES-AlvaroNeural"],
}
TARGET_LUFS = -14.0
CHROME_CANDIDATES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
HEADLESS_GLOBS = [".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
                  ".cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell",
                  ".cache/ms-playwright/chromium-*/chrome-linux*/chrome",
                  "Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
                  # portable Chromium unpacked by hand or by a tool into a user data or tools folder
                  ".local/share/*/chrome-linux*/chrome", ".*/tools/chromium-*/chrome-linux*/chrome"]
ABS_GLOBS = ["/opt/*/chrome-linux*/chrome", "/opt/chromium*/chrome"]
CHROME_START_TIMEOUT = 15  # a binary missing a library fails in about 1 s; a healthy cold start takes a few
# a binary that can't even load (missing shared library, wrong architecture, gone, not executable) fails the same way
# with or without the sandbox, so it gets one start; any other failure (a sandbox message, or a bare crash dump in a
# container) is retried once with --no-sandbox. Errno phrases only count on the OSError from starting the process:
# Chrome's own stderr is full of harmless "No such file or directory" lines (crashpad, dbus).
NO_RETRY_ERR_RE = re.compile(r"error while loading shared libraries|exec format error|^\[Errno (?:2|8|13)\]", re.I)


class KitError(Exception):
    def __init__(self, msg: str, fix: str):
        super().__init__(msg)
        self.fix = fix


def tool(name: str) -> str | None:
    found = os.environ.get(name.upper()) or shutil.which(name)
    return found if found and os.path.exists(found) else None


def chrome_candidates(home: Path | None = None, root: Path = Path("/")) -> list[str]:
    out = []
    for cand in [os.environ.get("CHROME"), *CHROME_CANDIDATES]:
        if cand:
            path = os.path.abspath(cand) if os.sep in cand else shutil.which(cand)
            if path and os.path.exists(path):
                out.append(path)

    def newest_first(hits):
        return sorted(hits, key=lambda p: [int(n) for n in re.findall(r"\d+", str(p))], reverse=True)

    home = home or Path.home()
    for pattern in HEADLESS_GLOBS:
        out += [str(p) for p in newest_first(p for p in home.glob(pattern) if os.access(p, os.X_OK))]
    for pattern in ABS_GLOBS:
        out += [str(p) for p in newest_first(p for p in root.glob(pattern.lstrip("/")) if os.access(p, os.X_OK))]
    return list(dict.fromkeys(out))


def chrome_starts(binary: str, no_sandbox: bool) -> tuple[bool, str]:
    """Start the binary once on a tiny local page: a path that exists can still miss libraries or
    crash in a container without user namespaces (which needs --no-sandbox)."""
    args = [binary, "--headless=new", "--disable-gpu", *(["--no-sandbox"] if no_sandbox else []),
            "--dump-dom", "data:text/html,<p>mvideo-ok</p>"]
    try:
        res = subprocess.run(args, capture_output=True, text=True, timeout=CHROME_START_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    if "mvideo-ok" in res.stdout:
        return True, ""
    return False, " | ".join((res.stderr or "").strip().splitlines()[-2:])[:300]


def chrome_cache_path() -> Path:
    """Where the Chrome that started last time is remembered, so later commands skip the search."""
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "marketing-video" / "chrome.json"


def read_chrome_cache() -> dict | None:
    p = chrome_cache_path()
    try:
        # the cached path is executed later: trust only a regular file this user owns and nobody else can write.
        # Checked on the open descriptor (no symlink followed), so the file can't be swapped between check and read.
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))  # a FIFO can't hang it
        with os.fdopen(fd, encoding="utf-8") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            if os.name == "posix" and (st.st_uid != os.getuid() or st.st_mode & 0o022):
                return None
            c = json.loads(f.read())
    except (OSError, ValueError):
        return None
    if isinstance(c, dict) and isinstance(c.get("path"), str) and os.path.isfile(c["path"]):
        return {"path": c["path"], "no_sandbox": c.get("no_sandbox") is True}
    return None


def write_chrome_cache(path: str, no_sandbox: bool) -> None:
    p = chrome_cache_path()
    try:  # best effort: a read-only home only means the next command searches again
        p.parent.mkdir(parents=True, exist_ok=True)
        # a fresh 0600 file swapped in atomically: never follows a planted symlink, and replaces a stale file
        # another user left (read_chrome_cache ignores a cache others can write or own)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".chrome-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"path": path, "no_sandbox": no_sandbox}, f)
            os.replace(tmp, p)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
    except OSError:
        pass


def start_mode(path: str) -> tuple[bool | None, str]:
    """(needs --no-sandbox, error): None when the binary doesn't start either way. A binary that can't load
    (missing library) costs one start; any other failure is retried once with the sandbox off."""
    ok, err = chrome_starts(path, False)
    if ok:
        return False, ""
    if not NO_RETRY_ERR_RE.search(err):
        ok, err2 = chrome_starts(path, True)
        if ok:
            return True, ""
        err = err2 or err
    return None, err


def find_chrome(explicit: str | None = None) -> tuple[str | None, bool, list[dict]]:
    """The first Chrome/Chromium that really starts: (path, needs --no-sandbox, what failed).
    --chrome is used alone: if it doesn't start, nothing else is tried. CHROME is tried first, and the search goes
    on if it doesn't start. With neither set, the binary cached by an earlier run comes first (in the mode that
    worked before, then the other mode), then the search. The binary that starts is cached for next time."""
    tried = []
    if explicit:  # --chrome: that binary or nothing (a bare name is looked up on PATH, a relative path made absolute)
        path = os.path.abspath(explicit) if os.sep in explicit else shutil.which(explicit)
        if not path or not os.path.exists(path):
            return None, False, [{"path": explicit, "error": "not found"}]
        mode, err = start_mode(path)
        if mode is None:
            return None, False, [{"path": path, "error": err}]
        write_chrome_cache(path, mode)
        return path, mode, tried
    cached = None if os.environ.get("CHROME") else read_chrome_cache()
    if cached:
        path, mode = cached["path"], cached["no_sandbox"]
        ok, err = chrome_starts(path, mode)  # one start in the mode that worked before
        if ok:
            return path, mode, tried
        if not NO_RETRY_ERR_RE.search(err):  # the host may have changed: the other sandbox mode, once
            ok, err = chrome_starts(path, not mode)
            if ok:
                write_chrome_cache(path, not mode)
                return path, not mode, tried
        tried.append({"path": path, "error": f"cached binary no longer starts: {err}"})
    for path in chrome_candidates():
        if cached and path == cached["path"]:
            continue  # already tried (both modes, or it can't load at all)
        mode, err = start_mode(path)
        if mode is not None:
            write_chrome_cache(path, mode)
            return path, mode, tried
        tried.append({"path": path, "error": err})
    return None, False, tried


def edge_tts_available() -> bool:
    try:
        import edge_tts  # noqa: F401
        return True
    except ImportError:
        return False


def preflight() -> dict:
    chrome, no_sandbox, tried = find_chrome()
    found = {"ffmpeg": tool("ffmpeg"), "ffprobe": tool("ffprobe"), "chrome": chrome, "chrome_no_sandbox": no_sandbox,
             "chrome_failed": tried, "uv": tool("uv"), "edge_tts_module": edge_tts_available(), "posix": os.name == "posix"}
    cache = read_chrome_cache()  # reported only when the next command will really use it (written and trusted)
    found["chrome_cache"] = str(chrome_cache_path()) if chrome and cache and cache["path"] == chrome else None
    voice = "ready" if found["edge_tts_module"] else ("via uv: uv run --with edge-tts python3 mvideo.py voice ..."
                                                       if found["uv"] else "missing")
    render = all([found["ffmpeg"], found["ffprobe"], found["chrome"], found["posix"]])
    fixes = []
    if not (found["ffmpeg"] and found["ffprobe"]):
        fixes.append("install ffmpeg (brew install ffmpeg / sudo apt install ffmpeg) or set FFMPEG and FFPROBE")
    if not found["chrome"]:
        fixes.append("no Chrome/Chromium starts here (chrome_failed lists why): install Chrome or Chromium, or "
                     "`npx @puppeteer/browsers install chrome-headless-shell@stable`, or run preflight once with "
                     "CHROME=/path/to/chrome (later commands reuse it from the cache)")
    if voice == "missing":
        fixes.append("install uv (https://docs.astral.sh/uv/) or `pip install edge-tts` for the free voice; or use --silent")
    return {"tools": found, "voice": voice, "render": "ready" if render else "missing", "fixes": fixes}


def check_rate(rate) -> str:
    """edge-tts takes a signed percentage ("+8%", "-5%"); anything else fails on every voice."""
    if not (isinstance(rate, str) and re.fullmatch(r"[+-]\d{1,3}%", rate)):
        raise KitError(f"voice rate {rate!r} is not a signed percentage", "use a rate like \"+8%\" or \"-5%\" (natural: -10% to +15%)")
    return rate


def read_json(p: Path, fix: str) -> dict:
    """A kit file the kit itself wrote; a missing or hand-broken one becomes Error: + Fix:, not a traceback."""
    if not p.exists():
        raise KitError(f"{p.name} not found", fix)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:  # JSONDecodeError and UnicodeDecodeError
        raise KitError(f"{p.name} is not valid JSON: {e}", fix) from None
    if not isinstance(data, dict):
        raise KitError(f"{p.name} must hold a JSON object", fix)
    return data


def render_meta(d: Path) -> dict:
    """out/render.json ({"vertical": {"music": true}}), or {} when it is missing or not in that shape."""
    p = d / "out" / "render.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        data = None
    if not (isinstance(data, dict) and all(isinstance(v, dict) for v in data.values())):
        print("warning: out/render.json is not in the kit's format; ignoring it (the next render rewrites it)", file=sys.stderr)
        return {}
    return data


def load_board(d: Path) -> dict:
    p = d / "storyboard.json"
    if not p.exists():
        raise KitError(f"{p} not found", "run `mvideo.py init <dir>` and write the storyboard first")
    try:
        board = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:  # JSONDecodeError and UnicodeDecodeError
        raise KitError(f"storyboard.json is not valid JSON: {e}", "fix the JSON and re-run") from None
    if not isinstance(board, dict):
        raise KitError("storyboard.json must be a JSON object with a \"scenes\" list", "see references/production.md → storyboard.json")
    if board.get("voice") is not None and not isinstance(board["voice"], dict):
        raise KitError("storyboard.json: voice must be an object like {\"name\": \"en-US-AndrewNeural\", \"rate\": \"+8%\"}",
                       "fix the voice field")
    vcfg = board.get("voice") or {}
    if vcfg.get("name") is not None and not (isinstance(vcfg["name"], str) and re.fullmatch(VOICE_RE, vcfg["name"])):
        raise KitError(f"storyboard.json: voice.name {vcfg['name']!r} is not an edge-tts voice name like en-US-AndrewNeural",
                       "pick one from `uvx edge-tts --list-voices`")
    if vcfg.get("rate") is not None:
        check_rate(vcfg["rate"])
    pron = board.get("pronounce")
    if pron is not None and not (isinstance(pron, dict) and all(
            isinstance(k, str) and re.fullmatch(r"\w(?:[\w'.-]{0,38}\w)?", k) and isinstance(v, str) and 0 < len(v) <= 80
            for k, v in pron.items())):
        raise KitError("storyboard.json: pronounce must map single words to how they are said, e.g. {\"logsnap\": \"log snap\"}",
                       "fix the pronounce field (one word per key, no spaces, no leading or trailing punctuation)")
    scenes = board.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise KitError("storyboard.json has no scenes", "add at least one scene with an id")
    seen = set()
    for i, s in enumerate(scenes):
        sid = s.get("id") if isinstance(s, dict) else None
        if not isinstance(sid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", sid):
            raise KitError(f"scene {i + 1} has no valid id (lowercase letters, digits, dashes)", "give every scene a unique id")
        if sid in seen:
            raise KitError(f"scene id {sid!r} is used twice", "give every scene a unique id")
        seen.add(sid)
        if not isinstance(s.get("vo", ""), str):
            raise KitError(f"scene {sid}: vo must be a string", "write the voice-over line as plain text")
        if s.get("min") is not None and not (isinstance(s["min"], (int, float)) and 0.3 <= s["min"] <= 60):
            raise KitError(f"scene {sid}: min must be 0.3–60 seconds", "fix the scene's min")
        if s.get("pad") is not None and not (isinstance(s["pad"], (int, float)) and 0 <= s["pad"] <= 2):
            raise KitError(f"scene {sid}: pad must be 0–2 seconds", "fix the scene's pad (silence after the line)")
    return board


def chunk_captions(words: list[dict], max_words: int = 3, max_chars: int = 18, max_gap: float = 0.35) -> list[dict]:
    """Group word timings into short caption chunks: at most max_words words and max_chars characters,
    broken at sentence ends and at pauses longer than max_gap. Each chunk lasts until the next one starts."""
    chunks: list[dict] = []
    cur: list[dict] = []

    def flush() -> None:
        if cur:
            chunks.append({"text": " ".join(w["text"] for w in cur), "start": cur[0]["start"], "end": cur[-1]["end"]})
            cur.clear()
    for w in words:
        if cur:
            text = " ".join(x["text"] for x in cur + [w])
            if len(cur) >= max_words or len(text) > max_chars or w["start"] - cur[-1]["end"] > max_gap \
                    or re.search(r"[.!?,;:]$", cur[-1]["text"]):
                flush()
        cur.append(w)
    flush()
    for a, b in zip(chunks, chunks[1:]):
        if b["start"] - a["end"] < 0.6:  # hold the chunk on screen until the next one appears
            a["end"] = b["start"]
    return chunks


TIME_DP = 4  # every time in timeline.json, scenes and words alike, has this many decimals


def build_timeline(board: dict, speech: dict[str, dict], fps: int = 30) -> dict:
    """speech maps scene id -> {"duration": s, "words": [{text, start, end}] (scene-relative)}.
    Scene lengths are whole frames, counted as integers so the total never drifts off the frame grid, and never
    shorter than the speech. Word times count from the scene's frame-based start and are rounded like the scene
    times, then held inside the scene, so scene.start <= first word.start and last word.end <= scene.end."""
    f, scenes, words = 0, [], []
    for s in board["scenes"]:
        sp = speech.get(s["id"], {"duration": 0.0, "words": []})
        pad = float(s.get("pad", 0.25))
        length = max(float(s.get("min", 1.5)), sp["duration"] + pad if sp["duration"] else 0.0)
        spoken = max([sp["duration"]] + [w["end"] for w in sp["words"]])
        n = max(1, round(length * fps), math.ceil(round(spoken * fps, 6)))  # round(…, 6): no float-noise extra frame
        t = f / fps
        start, end = round(t, TIME_DP), round((f + n) / fps, TIME_DP)
        scenes.append({"id": s["id"], "start": start, "end": end, "start_frame": f, "end_frame": f + n,
                       "speech": round(sp["duration"], TIME_DP)})
        for w in sp["words"]:
            ws = min(end, max(start, round(t + w["start"], TIME_DP)))
            words.append({"text": w["text"], "start": ws, "end": min(end, max(ws, round(t + w["end"], TIME_DP)))})
        f += n
    return {"duration": round(f / fps, TIME_DP), "frames": f, "fps": fps, "scenes": scenes, "words": words,
            "captions": chunk_captions(words)}


def run(cmd: list[str], what: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError:
        raise KitError(f"{cmd[0]} not found ({what})", "run `mvideo.py preflight` and install what it lists") from None
    except subprocess.CalledProcessError as e:
        raise KitError(f"{what} failed: {(e.stderr or '').strip()[-600:]}", "check the input file and re-run") from None


def tts_scene(text: str, voice: str, rate: str, mp3: Path, pron: dict | None = None) -> list[dict]:
    """Synthesize one line with edge-tts (free Microsoft Edge voices) and return word timings in seconds.
    `pron` respells words for the voice only ({"logsnap": "log snap"}); captions keep the written word."""
    import asyncio
    import edge_tts

    async def go() -> list[dict]:
        words = []
        comm = edge_tts.Communicate(speakable(text, pron), voice, rate=rate, boundary="WordBoundary")
        with mp3.open("wb") as f:
            async for ch in comm.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    start = ch["offset"] / 1e7
                    words.append({"text": ch["text"], "start": start, "end": start + ch["duration"] / 1e7})
        return words
    return attach_punctuation(text, asyncio.run(go()), pron)


def _split_token(tok: str) -> tuple[str, str, str]:
    m = re.fullmatch(r"([^\w]*)(.*?)([^\w]*)", tok)
    return (m.group(1), m.group(2), m.group(3)) if m else ("", tok, "")


def _spoken(tok: str, pron: dict | None) -> str:
    """Exact key first; a key with a lower-case letter ("logsnap", "Acme") also matches any case, while an
    all-caps acronym key ("US") matches only itself, so "Tell us" stays as written."""
    lead, core, trail = _split_token(tok)
    if pron and core:
        say = pron.get(core)
        if say is None:
            say = next((v for k, v in pron.items() if k != k.upper() and k.casefold() == core.casefold()), None)
        if say:
            return f"{lead}{say}{trail}"
    return tok


def speakable(text: str, pron: dict | None = None) -> str:
    """The line as the voice should say it: each word found in `pron` replaced by its respelling."""
    return " ".join(_spoken(t, pron) for t in re.findall(r"\S+", text))


def attach_punctuation(text: str, words: list[dict], pron: dict | None = None) -> list[dict]:
    """Map edge-tts word timings back onto the script's own words. The voice drops punctuation
    ("skills" for "skills.") and may say a respelled word as several ("log snap" for "logsnap"), so each
    timed word is matched, in order, to the spoken form of a written token; consecutive timed words of the
    same written token merge into one caption word with the written spelling and punctuation. A timed word
    that matches nothing keeps its bare text."""
    norm = lambda s: re.sub(r"[^\w]", "", s).lower()  # noqa: E731
    spoken = []  # (spoken word, index of the written token it belongs to)
    tokens = re.findall(r"\S+", text)
    for di, tok in enumerate(tokens):
        spoken += [(sw, di) for sw in _spoken(tok, pron).split()]
    out: list[dict] = []
    i, last_di, rest = 0, None, ""  # rest: the unspoken tail of the last matched spoken word ("snap" of "logsnap")
    for w in words:
        key, di = norm(w["text"]), None
        if key and rest.startswith(key) and out:  # the voice split one spoken word in two ("Ack" + "mee")
            out[-1]["end"], rest = w["end"], rest[len(key):]
            continue
        for j in range(i, min(i + 4, len(spoken))):
            if key and norm(spoken[j][0]).startswith(key):
                di, i, rest = spoken[j][1], j + 1, norm(spoken[j][0])[len(key):]
                break
        else:
            rest = ""
        if di is not None and di == last_di and out:
            out[-1]["end"] = w["end"]
            continue
        out.append({**w, "text": tokens[di] if di is not None else w["text"]})
        last_di = di
    return out


def leading_silence(ffmpeg: str, mp3: Path, db: float = -60.0) -> float | None:
    """Where the silence at the very start of the file ends, with silence meaning every sample below `db` dBFS for
    at least 20 ms. None when the file does not start with silence at that threshold."""
    res = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(mp3), "-af", f"silencedetect=noise={db:g}dB:d=0.02",
                          "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"silence_start: (-?[\d.]+)\s.*?silence_end: ([\d.]+)", res.stderr, re.S)
    return float(m.group(2)) if m and float(m.group(1)) <= 0.01 else None


def trim_lead(end: float | None) -> float:
    """The lead to cut for a leading silence ending at `end`: at most 0.6 s, minus 20 ms of margin."""
    return 0.0 if end is None else round(max(0.0, min(0.6, end) - 0.02), 3)


def audible_onset(ffmpeg: str, mp3: Path, db: float = -60.0) -> float:
    """Seconds of silence at the start of the file, at most 0.6 s, minus 20 ms of margin. Measured at -60 dB by
    default so a soft first consonant ("Th") counts as sound."""
    return trim_lead(leading_silence(ffmpeg, mp3, db))


def noise_floor_db(ffmpeg: str, mp3: Path, window: float = 0.3) -> tuple[float, float] | None:
    """(RMS level, peak level) in dBFS of the first `window` seconds, from astats' Overall block; -inf is digital
    silence. None when ffmpeg prints no level."""
    res = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(mp3), "-af", f"atrim=end={window},astats=metadata=0",
                          "-f", "null", "-"], capture_output=True, text=True)
    overall = res.stderr.rpartition("Overall")[2]
    rms = re.search(r"RMS level dB: (-?inf|-?[\d.]+)", overall)
    peak = re.search(r"Peak level dB: (-?inf|-?[\d.]+)", overall)
    return (float(rms.group(1)), float(peak.group(1))) if rms and peak else None


def onset_threshold(floor: tuple[float, float] | None) -> float:
    """Silence threshold for a clip with this (RMS, peak) floor: 10 dB over the RMS level and 3 dB over the peak
    (silencedetect tests every sample, so a noise peak must stay under it), clamped to -60..-35 dB."""
    if floor is None or not all(math.isfinite(v) for v in floor):
        return -60.0
    rms, peak = floor
    return round(min(-35.0, max(-60.0, rms + 10.0, peak + 3.0)), 1)


def measure_onset(ffmpeg: str, mp3: Path) -> tuple[float, float]:
    """(lead to trim, threshold used in dB). A clip that starts below -60 dB keeps that threshold, so clean
    edge-tts output trims as before. Only a clip with no silence at -60 dB, such as a recorded voice-over with a
    noise floor, gets a threshold set from the level of its first 0.3 s."""
    end, db = leading_silence(ffmpeg, mp3), -60.0
    if end is None:
        db = onset_threshold(noise_floor_db(ffmpeg, mp3))
        end = leading_silence(ffmpeg, mp3, db) if db > -60.0 else None
    return trim_lead(end), db


def voice_line(text: str, voice: str, rate: str, mp3: Path, pron: dict | None, ffmpeg: str, ffprobe: str) -> dict:
    """One scene's line: synthesize (3 tries, with backoff: the free service drops connections now and then),
    trim the leading silence to the measured audible onset, and shift the word timings by the same amount."""
    last: Exception | None = None
    for attempt in range(3):
        try:
            words = tts_scene(text, voice, rate, mp3, pron)
            if mp3.exists() and mp3.stat().st_size > 1000:
                break
            last = RuntimeError("no audio returned")
        except Exception as e:  # noqa: BLE001 — network errors from the free service vary by version
            last = e
        time.sleep(min(20, 2 * 2 ** attempt) * (1 + random.random() / 4))  # backoff jitter, not security
    else:
        raise KitError(f"no audio for {text[:40]!r}: {last}", "retry later")
    dur = float(run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                    "ffprobe").stdout.strip())
    lead, onset_db = measure_onset(ffmpeg, mp3)
    for w in words:
        w["start"], w["end"] = round(max(0.0, w["start"] - lead), 3), round(max(0.0, w["end"] - lead), 3)
    return {"duration": dur - lead, "words": words, "lead": lead, "onset_db": onset_db, "voice": voice}


def placeholders(board: dict, silent: bool) -> list[str]:
    """What still looks like the init skeleton: a TODO in the title, intent or a scene's vo or beat, and, unless
    silent, a scene whose vo is present but blank. A scene with no vo at all stays a deliberate silent scene."""
    found = [f"{k} has TODO" for k in ("title", "intent") if "TODO" in str(board.get(k) or "")]
    for s in board["scenes"]:
        found += [f"scene {s['id']}: {k} has TODO" for k in ("vo", "beat") if "TODO" in str(s.get(k) or "")]
        if not silent and "vo" in s and not s["vo"].strip():
            found.append(f"scene {s['id']}: vo is empty")
    return found


def cmd_voice(d: Path, voice: str | None, rate: str | None, silent: bool) -> dict:
    d = d.resolve()
    board = load_board(d)
    left = placeholders(board, silent)
    if left:
        raise KitError("storyboard.json still holds placeholders: " + "; ".join(left),
                       "write the approved script into storyboard.json (a real title and every vo line, no TODO); "
                       "remove vo from a scene that is meant to be silent")
    cfg = board.get("voice") or {}
    voice = voice or cfg.get("name") or DEFAULT_VOICE
    if not re.fullmatch(VOICE_RE, voice):
        raise KitError(f"{voice!r} is not an edge-tts voice name like en-US-AndrewNeural", "pick one from `uvx edge-tts --list-voices`")
    rate = check_rate(rate or cfg.get("rate") or "+0%")
    ffmpeg, ffprobe = tool("ffmpeg"), tool("ffprobe")
    if not (ffmpeg and ffprobe):
        raise KitError("ffmpeg/ffprobe not found", "install ffmpeg or set FFMPEG and FFPROBE")
    audio = d / "audio"
    audio.mkdir(exist_ok=True)
    speech: dict[str, dict] = {}
    used = voice
    if not silent:
        if not edge_tts_available():
            raise KitError("the edge_tts module is not importable",
                           "run this step as `uv run --with edge-tts python3 mvideo.py voice <dir>`, or pass --silent")
        pron = board.get("pronounce")
        lines = [(s["id"], s.get("vo", "").strip()) for s in board["scenes"] if s.get("vo", "").strip()]
        for sid, text in lines:
            if re.search(r"\d[.,]\d", text):
                print(f"warning: scene {sid}: a decimal in vo splits into several captions; spell numbers out "
                      "(\"two point five\")", file=sys.stderr)
        # Same locale only: a French line is never read by an English fallback voice. When the requested voice
        # fails, every scene is voiced again with the fallback, so one video never mixes two voices.
        locale = "-".join(voice.split("-")[:2])
        candidates = [voice] + [v for v in FALLBACK_VOICES.get(locale, []) if v != voice]
        last: Exception | None = None
        for k, used in enumerate(candidates):
            try:
                speech = {sid: voice_line(text, used, rate, audio / f"{sid}.mp3", pron, ffmpeg, ffprobe)
                          for sid, text in lines}
                break
            except KitError as e:
                last = e
                more = f"; trying {candidates[k + 1]}" if k + 1 < len(candidates) else ""
                print(f"warning: voice {used} failed ({e}){more}", file=sys.stderr)
        else:
            raise KitError(f"edge-tts gave no audio with {', '.join(candidates)}: {last}",
                           "retry in a minute (the free service rate-limits), pass --voice with another voice of "
                           "this language (`uvx edge-tts --list-voices`), or re-run with --silent for a captions-only cut")
        if used != voice:
            print(f"warning: the requested voice {voice} failed; the whole video uses {used}", file=sys.stderr)
    tl = build_timeline(board, speech)
    for sc in tl["scenes"]:  # the silence threshold each trim used, so a bad trim can be diagnosed
        if "onset_db" in speech.get(sc["id"], {}):
            sc["onset_db"] = speech[sc["id"]]["onset_db"]
    tl["voice"] = None if silent else {"name": used, "requested": voice, "rate": rate, "engine": "edge-tts (free)",
                                       "per_scene": {sid: sp["voice"] for sid, sp in speech.items()}}
    # one voice track the exact length of the video: each scene's speech, then silence to the scene end
    parts = []
    for sc in tl["scenes"]:
        wav = audio / f"{sc['id']}.wav"
        length = sc["end"] - sc["start"]
        src = audio / f"{sc['id']}.mp3"
        inp = ["-i", str(src)] if sc["id"] in speech else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        lead = speech.get(sc["id"], {}).get("lead", 0.0)
        trim = f"atrim=start={lead:.3f},asetpts=PTS-STARTPTS," if lead else ""
        run([ffmpeg, "-v", "error", "-y", *inp, "-af", f"{trim}aresample=48000,apad,atrim=0:{length:.3f}", "-ac", "2", "-ar", "48000",
             str(wav)], f"padding scene {sc['id']}")
        parts.append(wav)
    lst = audio / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    run([ffmpeg, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "pcm_s16le", str(d / "voice.wav")],
        "joining the voice track")
    (d / "timeline.json").write_text(json.dumps(tl, indent=2), encoding="utf-8")
    return {"ok": True, "duration": tl["duration"], "scenes": len(tl["scenes"]), "captions": len(tl["captions"]),
            "voice": tl["voice"], "timeline": str(d / "timeline.json")}


class Browser:
    """One headless Chrome over --remote-debugging-pipe (CDP, fd 3 in / fd 4 out, NUL-delimited JSON)."""

    def __init__(self, binary: str, no_sandbox: bool = False):
        import fcntl
        to_r, self.to_w = os.pipe()
        self.from_r, from_w = os.pipe()

        def plumb() -> None:
            r, w = fcntl.fcntl(to_r, fcntl.F_DUPFD, 10), fcntl.fcntl(from_w, fcntl.F_DUPFD, 10)
            os.dup2(r, 3)
            os.dup2(w, 4)
            os.set_inheritable(3, True)
            os.set_inheritable(4, True)
        self.profile = tempfile.mkdtemp(prefix="mvideo-chrome-")
        self.proc = subprocess.Popen(
            [binary, "--headless=new", "--remote-debugging-pipe", "--disable-gpu", "--hide-scrollbars",
             "--allow-file-access-from-files", "--force-color-profile=srgb", "--no-first-run", "--mute-audio",
             *(["--no-sandbox"] if no_sandbox else []),
             "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
             # second network block under the CDP one: every request (WebSockets included, which CDP's URL block
             # misses) goes to a dead local proxy, loopback too; file:// scenes are unaffected
             "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
             "--webrtc-ip-handling-policy=disable_non_proxied_udp",  # WebRTC/STUN would bypass the proxy
             f"--user-data-dir={self.profile}", "about:blank"],
            preexec_fn=plumb, close_fds=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(to_r)
        os.close(from_w)
        self.buf, self.next_id, self.session = b"", 0, None

    def send(self, method: str, params: dict | None = None, timeout: float = 60) -> dict:
        self.next_id += 1
        msg = {"id": self.next_id, "method": method, "params": params or {}}
        if self.session and not method.startswith(("Target.", "Browser.")):
            msg["sessionId"] = self.session
        try:
            os.write(self.to_w, json.dumps(msg).encode() + b"\0")
        except OSError:
            raise KitError(f"Chrome exited before {method}", "run `mvideo.py preflight`; pass --chrome with a binary that starts") from None
        deadline = time.monotonic() + timeout
        while True:
            while b"\0" not in self.buf:
                left = deadline - time.monotonic()
                if left <= 0 or self.proc.poll() is not None or not select.select([self.from_r], [], [], left)[0]:
                    raise KitError(f"Chrome stopped answering during {method}", "re-run; pass --chrome with another build if it repeats")
                chunk = os.read(self.from_r, 1 << 20)
                if not chunk:
                    raise KitError(f"Chrome closed the pipe during {method}", "re-run; pass --chrome with another build")
                self.buf += chunk
            raw, self.buf = self.buf.split(b"\0", 1)
            reply = json.loads(raw)
            if reply.get("id") == self.next_id:
                if "error" in reply:
                    raise KitError(f"Chrome rejected {method}: {reply['error'].get('message')}", "use a current Chrome")
                return reply.get("result", {})

    def open(self, url: str, w: int, h: int) -> None:
        target = self.send("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = self.send("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False})
        # block every network request: scenes must be local, and a remote asset would make frames non-deterministic
        self.send("Network.enable")
        self.send("Network.setBlockedURLs", {"urls": ["http://*", "https://*", "ws://*", "wss://*"]})
        self.send("Page.navigate", {"url": url})
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if self.js("window.__ready === true"):
                return
            time.sleep(0.05)
        raise KitError("scenes.html never set window.__ready = true within 60 s",
                       "open scenes.html in a browser and fix the console error; keep every asset local")

    def js(self, expression: str):
        res = self.send("Runtime.evaluate", {"expression": expression, "awaitPromise": True, "returnByValue": True})
        if "exceptionDetails" in res:
            detail = res["exceptionDetails"].get("exception", {}).get("description") or res["exceptionDetails"].get("text")
            raise KitError(f"scenes.html script error: {detail}", "fix scenes.html and re-run")
        return res.get("result", {}).get("value")

    def capture(self) -> bytes:
        return base64.b64decode(self.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})["data"])

    def close(self) -> None:
        try:
            if self.proc.poll() is None:
                os.write(self.to_w, json.dumps({"id": 0, "method": "Browser.close"}).encode() + b"\0")
                self.proc.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()
        finally:
            for fd in (self.to_w, self.from_r):
                try:
                    os.close(fd)
                except OSError:
                    pass
            shutil.rmtree(self.profile, ignore_errors=True)


def render_one(d: Path, fmt: str, tl: dict, chrome: tuple[str, bool], music: Path | None, fps: int = 30) -> dict:
    ffmpeg = tool("ffmpeg")
    w, h = FORMATS[fmt]
    frames = int(tl.get("frames") or round(tl["duration"] * fps))
    out = d / "out"
    out.mkdir(exist_ok=True)
    dest, tmp = out / f"{fmt}.mp4", out / f".{fmt}.partial.mp4"
    voice = d / "voice.wav"
    ins = ["-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-"]
    ins += ["-i", str(voice)] if voice.exists() else ["-f", "lavfi", "-t", f"{tl['duration']:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    norm = f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"
    if music:
        ins += ["-stream_loop", "-1", "-i", str(music)]
        mix = f"[2:a]volume=0.12,atrim=0:{tl['duration']:.3f}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,{norm}[a]"
    elif tl.get("voice"):
        mix = f"[1:a]{norm}[a]"
    else:  # a silent cut: loudnorm on pure silence yields NaN and the AAC encoder refuses it
        mix = "[1:a]anull[a]"
    enc = subprocess.Popen([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *ins, "-filter_complex", mix,
                            "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            "-preset", "medium", "-crf", "20", "-maxrate", "12M", "-bufsize", "24M", "-g", str(fps),
                            "-keyint_min", str(fps), "-sc_threshold", "0", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                            "-t", f"{tl['duration']:.3f}", "-movflags", "+faststart", str(tmp)],
                           stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    browser = Browser(*chrome)
    started = time.monotonic()

    def ffmpeg_failed() -> KitError:
        try:
            enc.stdin.close()
        except OSError:
            pass
        err = enc.stderr.read().decode(errors="replace")
        enc.wait()
        return KitError(f"ffmpeg failed on {fmt}: {err.strip()[-600:]}",
                        "use an ffmpeg built with libx264 and aac (`ffmpeg -encoders | grep -E 'libx264|aac'`), or set FFMPEG")
    try:
        browser.open((d / "scenes.html").resolve().as_uri(), w, h)
        browser.js(f"window.__setup({json.dumps({'timeline': tl, 'format': fmt, 'width': w, 'height': h})})")
        for i in range(frames):
            browser.js(f"window.__seek({i / fps!r}, {i})")
            try:
                enc.stdin.write(browser.capture())
            except BrokenPipeError:  # ffmpeg quit (no libx264, a bad option): its stderr says why
                raise ffmpeg_failed() from None
        enc.stdin.close()
        err = enc.stderr.read().decode(errors="replace")
        if enc.wait() != 0:
            raise KitError(f"ffmpeg failed on {fmt}: {err.strip()[-600:]}",
                           "use an ffmpeg built with libx264 and aac (`ffmpeg -encoders | grep -E 'libx264|aac'`), or set FFMPEG")
        tmp.replace(dest)
    except BaseException:
        if enc.poll() is None:
            enc.kill()
            enc.wait()
        if enc.stdin and not enc.stdin.closed:
            try:
                enc.stdin.close()
            except OSError:
                pass
        tmp.unlink(missing_ok=True)
        raise
    finally:
        browser.close()
        if enc.stderr:
            enc.stderr.close()
    return {"format": fmt, "file": str(dest), "size": f"{w}x{h}", "frames": frames,
            "seconds": tl["duration"], "render_s": round(time.monotonic() - started, 1)}


def chrome_for_scenes(chrome: str | None) -> tuple[str, bool]:
    """The guards render and preview share before they start Chrome: POSIX, ffmpeg, a Chrome that starts."""
    if os.name != "posix":
        raise KitError("rendering drives Chrome over a POSIX pipe", "render on macOS, Linux or WSL")
    if not tool("ffmpeg"):
        raise KitError("ffmpeg missing", "install ffmpeg or set FFMPEG")
    binary, no_sandbox, tried = find_chrome(chrome)
    if not binary:
        raise KitError(f"no Chrome/Chromium starts here: {tried}", "run `mvideo.py preflight` and install what it lists, or pass --chrome")
    return binary, no_sandbox


def cmd_render(d: Path, fmt: str, music: str | None, chrome: str | None) -> dict:
    d = d.resolve()
    tl = read_json(d / "timeline.json", "run the voice step first (`mvideo.py voice <dir>`)")
    if not (d / "scenes.html").exists():
        raise KitError("scenes.html not found", "run `mvideo.py init <dir>` and adapt scenes.html")
    m = Path(music) if music else None
    if m and not m.is_file():
        raise KitError(f"music file {m} not found", "pass a local audio file you have the rights to, or drop --music")
    binary, no_sandbox = chrome_for_scenes(chrome)
    fmts = list(FORMATS) if fmt == "all" else [fmt]
    outputs = [render_one(d, f, tl, (binary, no_sandbox), m) for f in fmts]
    # remember which cuts carry music: `check` warns when a Short with third-party music runs over 60 s
    meta_p = d / "out" / "render.json"
    meta = render_meta(d)
    meta.update({f: {"music": bool(m)} for f in fmts})
    meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"ok": True, "chrome": binary, "sandbox": not no_sandbox, "outputs": outputs}


def probe(path: Path) -> dict:
    ffprobe = tool("ffprobe")
    data = json.loads(run([ffprobe, "-v", "error", "-show_entries",
                           "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt",
                           "-of", "json", str(path)], "ffprobe").stdout)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    return {"duration": float(data["format"]["duration"]), "bytes": int(data["format"]["size"]),
            "vcodec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"),
            "fps": round(int(num) / max(1, int(den or 1)), 2), "pix_fmt": v.get("pix_fmt"), "acodec": a.get("codec_name")}


def loudness(path: Path) -> float | None:
    res = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", res.stderr)
    return float(m[-1]) if m else None


def evaluate(fmt: str, p: dict, lufs: float | None, silent: bool = False) -> tuple[list[str], list[str], dict]:
    blockers, warnings = [], []
    w, h = FORMATS[fmt] if fmt in FORMATS else X_FORMATS[fmt][1:]
    if (p["width"], p["height"]) != (w, h):
        blockers.append(f"size {p['width']}x{p['height']}, expected {w}x{h}")
    if p["vcodec"] != "h264" or p["pix_fmt"] != "yuv420p":
        blockers.append(f"video is {p['vcodec']}/{p['pix_fmt']}, platforms want h264/yuv420p")
    if p["acodec"] != "aac":
        blockers.append("no AAC audio track")
    if not 23 <= p["fps"] <= 60:
        blockers.append(f"{p['fps']} fps is outside 23–60")
    if p.get("bytes", 0) > MAX_BYTES:
        blockers.append(f"{p['bytes'] / 1048576:.0f} MB is over the 300 MB upload limit (Instagram API)")
    mbps = p.get("bytes", 0) * 8 / 1e6 / max(p["duration"], 0.001)
    if mbps > MAX_MBPS:
        blockers.append(f"{mbps:.1f} Mbps average is over Instagram's 25 Mbps")
    if p["duration"] < 3:
        warnings.append(f"{p['duration']:.1f} s is under the 3 s minimum of Instagram and Facebook Reels")
    if not silent and lufs is not None and abs(lufs - TARGET_LUFS) > 2.5:
        warnings.append(f"loudness {lufs} LUFS, target {TARGET_LUFS} ±2.5")
    fits = {plat: p["duration"] <= cap for plat, cap in PLATFORMS[fmt].items()}
    for plat, ok in fits.items():
        if not ok:
            warnings.append(f"{p['duration']:.1f} s is over {plat}'s {PLATFORMS[fmt][plat]} s limit: cut a shorter version for it")
    return blockers, warnings, fits


def sheet_times(tl: dict) -> list[float]:
    """QA tile times: frame 0, the end of the first scene (after its reveals; its midpoint often equals frame 0
    for a static hook), then the middle of every later scene."""
    times = [0.0]
    for i, s in enumerate(tl["scenes"]):
        times.append(round(max(s["start"], s["end"] - 0.2), 2) if i == 0 else round((s["start"] + s["end"]) / 2, 2))
    return times


def tile_sheet(seq: Path, n: int, sheet: Path) -> None:
    """Tile n numbered frames (seq is an ffmpeg pattern such as .vertical-%02d.png) into one JPEG: 360 px wide
    tiles, at most 4 per row, 6 px white padding. `check` and `preview` both build their sheets here."""
    cols = min(4, n)
    rows = -(-n // cols)
    run([tool("ffmpeg"), "-v", "error", "-y", "-framerate", "1", "-i", str(seq),
         "-vf", f"scale=360:-2,tile={cols}x{rows}:padding=6:color=white", "-frames:v", "1", str(sheet)],
        "building the contact sheet")


def contact_sheet(d: Path, fmt: str, tl: dict) -> str:
    ffmpeg = tool("ffmpeg")
    qa = d / "out" / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    times = sheet_times(tl)
    tiles = []
    for i, t in enumerate(times[:16]):
        f = qa / f".{fmt}-{i:02d}.png"
        run([ffmpeg, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(d / "out" / f"{fmt}.mp4"), "-frames:v", "1",
             "-vf", "scale=360:-2", str(f)], "extracting a QA frame")
        tiles.append(f)
    sheet = qa / f"{fmt}-sheet.jpg"
    tile_sheet(qa / f".{fmt}-%02d.png", len(tiles), sheet)
    for f in tiles:
        f.unlink(missing_ok=True)
    return str(sheet)


# Drawn once after __setup, outside every <section>: the safe area's edge as a line just outside it (a CSS outline)
# and a light tint over the margins, sized to stay visible in a 360 px tile. Margins come from the page's own
# --pad-* (plain px only), else SAFE_PADS. Returns [top, bottom, left, right].
GUIDES_JS = """((fb, stroke) => {
  const cs = getComputedStyle(document.body);
  const px = (name, i) => { const m = /^\\s*(\\d+(?:\\.\\d+)?)px\\s*$/.exec(cs.getPropertyValue(name)); return m ? +m[1] : fb[i]; };
  const p = [px("--pad-t", 0), px("--pad-b", 1), px("--pad-x", 2), px("--pad-r", 3)];
  const g = document.createElement("div");
  g.id = "mvideo-guides";
  g.style.cssText = "position:fixed;z-index:99999;pointer-events:none;box-sizing:border-box;" +
    `top:${p[0]}px;bottom:${p[1]}px;left:${p[2]}px;right:${p[3]}px;` +
    `outline:${stroke}px dashed #ff2bd6;box-shadow:0 0 0 100000px rgba(255,43,214,.16)`;
  document.body.appendChild(g);
  return p;
})(%s, %d)"""


def preview_one(d: Path, fmt: str, tl: dict, chrome: tuple[str, bool], guides: bool) -> dict:
    w, h = FORMATS[fmt]
    fps = int(tl.get("fps") or 30)
    out = d / "out" / "preview"
    out.mkdir(parents=True, exist_ok=True)
    times = sheet_times(tl)[:16]
    sheet, tmp = out / f"{fmt}-sheet.jpg", out / f".{fmt}-sheet.partial.jpg"
    frames: list[Path] = []
    started = time.monotonic()
    browser = Browser(*chrome)
    try:
        browser.open((d / "scenes.html").resolve().as_uri(), w, h)
        browser.js(f"window.__setup({json.dumps({'timeline': tl, 'format': fmt, 'width': w, 'height': h})})")
        pads = browser.js(GUIDES_JS % (json.dumps(SAFE_PADS[fmt]), max(3, round(w / 180)))) if guides else None
        for i, t in enumerate(times):
            browser.js(f"window.__seek({t!r}, {round(t * fps)})")
            f = out / f".{fmt}-{i:02d}.png"
            frames.append(f)
            f.write_bytes(browser.capture())
        tile_sheet(out / f".{fmt}-%02d.png", len(frames), tmp)
        tmp.replace(sheet)
    finally:
        browser.close()
        for f in frames:
            f.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    return {"format": fmt, "sheet": str(sheet), "tiles": len(times), "times": times, "guides": pads,
            "preview_s": round(time.monotonic() - started, 1)}


def cmd_preview(d: Path, fmt: str, chrome: str | None, guides: bool = True) -> dict:
    """A layout check without a render: one frame per contact-sheet time, tiled like `check`'s sheet. Without
    timeline.json the scene lengths come from each storyboard scene's min (default 1.5 s) and there are no captions."""
    d = d.resolve()
    if not (d / "scenes.html").exists():
        raise KitError("scenes.html not found", "run `mvideo.py init <dir>` and adapt scenes.html")
    voiced = (d / "timeline.json").exists()
    tl = read_json(d / "timeline.json", "run `mvideo.py voice <dir>` again, or delete timeline.json") if voiced \
        else build_timeline(load_board(d), {})
    binary, no_sandbox = chrome_for_scenes(chrome)
    fmts = list(FORMATS) if fmt == "all" else [fmt]
    outputs = [preview_one(d, f, tl, (binary, no_sandbox), guides) for f in fmts]
    return {"ok": True, "timeline": "timeline.json" if voiced else "storyboard min (no captions)",
            "seconds": tl["duration"], "chrome": binary, "sandbox": not no_sandbox, "outputs": outputs}


def cmd_check(d: Path) -> tuple[dict, int]:
    d = d.resolve()  # every path this command reports or writes to JSON is absolute, whatever form <dir> took
    outs = sorted((d / "out").glob("*.mp4")) if (d / "out").exists() else []
    outs = [o for o in outs if o.stem in FORMATS or o.stem in X_FORMATS]
    if not outs:
        raise KitError("no rendered video in out/", "run the render step first")
    tl = read_json(d / "timeline.json", "run the voice step, then render, then check")
    rmeta = render_meta(d)
    report = {"files": [], "blocking": 0}
    for o in outs:
        p = probe(o)
        lufs = loudness(o)
        blockers, warnings, fits = evaluate(o.stem, p, lufs, silent=not tl.get("voice"))
        src_fmt = X_FORMATS.get(o.stem, (o.stem,))[0]
        if rmeta.get(src_fmt, {}).get("music") and o.stem == "vertical" and p["duration"] > 60:
            warnings.append("music is mixed in and the cut is over 60 s: YouTube blocks a Short over 1 min that gets "
                            "any copyright claim, so keep the Shorts upload ≤ 60 s or drop third-party music")
        if abs(p["duration"] - tl["duration"]) > 0.25:
            blockers.append(f"duration {p['duration']:.2f} s, timeline says {tl['duration']:.2f} s")
        src = X_FORMATS.get(o.stem, (None,))[0]
        if src and (d / "out" / f"{src}.mp4").exists() and o.stat().st_mtime < (d / "out" / f"{src}.mp4").stat().st_mtime:
            blockers.append(f"{o.name} is older than out/{src}.mp4: run `mvideo.py x <dir>` again")
        report["files"].append({"file": str(o), "format": o.stem, **p, "lufs": lufs, "platforms": fits,
                                "blockers": blockers, "warnings": warnings, "sheet": contact_sheet(d, o.stem, tl)})
        report["blocking"] += len(blockers)
    report["warnings"] = leftovers(d)
    for w in report["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    (d / "out" / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report, (2 if report["blocking"] else 0)


def leftovers(d: Path) -> list[str]:
    """Non-blocking: scenes.html still holds the skeleton's TODO or the example's fictional Acme (case-sensitive)."""
    p = d / "scenes.html"
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    why = {"TODO": "a placeholder from the init skeleton", "Acme": "the fictional product of the init --example sample"}
    out = []
    for word, what in why.items():
        hits = [i + 1 for i, line in enumerate(lines) if word in line]
        if hits:
            out.append(f"scenes.html still contains {word!r} ({what}) on line {', '.join(map(str, hits[:5]))}"
                       f"{' …' if len(hits) > 5 else ''}: replace it with the real scene")
    return out

# transcribe: hear voice.wav back with a local speech-to-text model and compare it with the vo lines, so a
# mispronounced product name is caught when no one can listen (references/production.md → QA loop, step 3).
WHISPER_FIX = ("run this step as `uv run --with faster-whisper --with 'av>=14,<16' python3 mvideo.py transcribe <dir>` "
               "(free and local; uv installs it once, which needs network access; newer PyAV releases break faster-whisper)")
WER_THRESHOLD = 0.15
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def _number_words(n: int) -> str:
    """0-999 as words ("forty two"): whisper writes "42" where the script says "forty-two"."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _number_words(n % 100))


def words_of(text: str) -> list[str]:
    """Casefolded words to compare: punctuation dropped, hyphens and slashes split ("hands-free" → hands free),
    % and & spelled out, whole numbers under 1000 written as words, and a run of single letters joined into one
    word, so a spelled acronym ("A S M", "I.D.D.") compares equal to the written one."""
    t = text.replace("\N{RIGHT SINGLE QUOTATION MARK}", "'").replace("%", " percent ").replace("&", " and ")
    words: list[str] = []
    for raw in re.sub(r"[-\N{EN DASH}\N{EM DASH}/_]", " ", t).split():
        core = re.sub(r"[^\w']", "", raw).strip("'").casefold()
        if core.isdigit() and int(core) < 1000:
            words += _number_words(int(core)).split()
        elif core:
            words.append(core)
    out: list[str] = []
    i = 0
    while i < len(words):
        j = i
        while j < len(words) and len(words[j]) == 1 and words[j].isalpha():
            j += 1
        if j - i >= 2:
            out.append("".join(words[i:j]))
            i = j
        else:
            out.append(words[i])
            i += 1
    return out


def align(ref: list[str], hyp: list[str]) -> list[tuple[str | None, str | None]]:
    """Minimum-edit (Levenshtein) word alignment of the expected words with the heard ones, as pairs in order:
    (word, word) matched or substituted, (word, None) missed, (None, word) added. Among equal-cost alignments the
    one that pairs words earliest wins (the table is built on the reversed lines and traced back from their end)."""
    ref, hyp = ref[::-1], hyp[::-1]
    n, m = len(ref), len(hyp)
    d = [[i + j if i == 0 or j == 0 else 0 for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]), d[i - 1][j] + 1, d[i][j - 1] + 1)
    pairs: list[tuple[str | None, str | None]] = []
    i, j = n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            pairs.append((ref[i - 1], hyp[j - 1]))
            i, j = i - 1, j - 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            pairs.append((ref[i - 1], None))
            i -= 1
        else:
            pairs.append((None, hyp[j - 1]))
            j -= 1
    return pairs


def word_error_rate(ref: list[str], hyp: list[str]) -> float:
    """(substituted + missed + added words) / expected words; 0 for two empty lines, 1 when only noise was heard."""
    if not ref:
        return 0.0 if not hyp else 1.0
    return sum(1 for a, b in align(ref, hyp) if a != b) / len(ref)


def merged_sound(a: str | None, b: str | None) -> bool:
    """A merged sound at a word boundary: one word is the other plus one or two letters at its start or end
    ("fix" / "fixed", "hands" / "hand", "traced" / "trace"). Whisper blurs these where words run together, so
    they mean "listen to confirm", not a failure. Words under three letters never count ("IDD" / "ID")."""
    if not a or not b or a == b:
        return False
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 3 and 1 <= len(long_) - len(short) <= 2 and (long_.startswith(short) or long_.endswith(short))


def product_names(board: dict) -> list[str]:
    """The words checked one by one: every pronounce key, every word with two or more capitals (IDD, LogSnap),
    and every capitalised word that does not open a sentence ("try Acme today")."""
    names: dict[str, str] = {}
    for k in board.get("pronounce") or {}:
        names.setdefault(k.casefold(), k)
    for s in board["scenes"]:
        opens = True
        for tok in re.findall(r"\S+", s.get("vo") or ""):
            core = _split_token(tok)[1]
            if core and core != "I" and (sum(c.isupper() for c in core) >= 2 or (core[0].isupper() and not opens)):
                names.setdefault(core.casefold(), core)
            opens = bool(re.search(r"[.!?:]['\")\N{RIGHT DOUBLE QUOTATION MARK}]*$", tok))
    return list(names.values())


def _count(seq: list[str], sub: list[str]) -> int:
    k = len(sub)
    return sum(1 for i in range(len(seq) - k + 1) if seq[i:i + k] == sub) if k else 0


def _heard_at(pairs: list[tuple[str | None, str | None]], start: int, k: int) -> str:
    """What was heard in place of expected words start … start+k-1: their aligned words plus the words added
    around them, up to the neighbouring expected words ("ID de" for "IDD" heard as "ID de-flips")."""
    pos = [i for i, (a, _) in enumerate(pairs) if a is not None]
    lo = pos[start - 1] + 1 if start > 0 else 0
    hi = pos[start + k] if start + k < len(pos) else len(pairs)
    return " ".join(b for _, b in pairs[lo:hi] if b is not None)


def compare_scene(vo: str, heard: str, pron: dict | None, names: list[str], threshold: float = WER_THRESHOLD) -> dict:
    """Compare one scene's script line with what whisper heard. The line is scored as written and as the voice
    says it (the pronounce respellings), and the better reading counts, so "log snap" heard for "logsnap" is right.
    A merged sound is listed under "listen" and left out of wer_firm, the rate the threshold applies to.
    A product name not heard is a "names" entry and flags the scene whatever its rate."""
    hyp = words_of(heard)
    best = None
    for form in dict.fromkeys([vo, speakable(vo, pron)]):
        ref = words_of(form)
        diffs = [(a, b) for a, b in align(ref, hyp) if a != b]
        soft = [(a, b) for a, b in diffs if merged_sound(a, b)]
        key = (len(diffs) - len(soft), len(diffs))
        if best is None or key < best[0]:
            best = (key, ref, diffs, soft)
    (firm, total), ref, diffs, soft = best
    written = words_of(vo)
    wpairs = align(written, hyp)
    misheard = []
    for name in names:
        nw, sw = words_of(name), words_of(speakable(name, pron))
        expected = _count(written, nw)
        if not expected:
            continue
        if _count(hyp, nw) + (_count(hyp, sw) if sw != nw else 0) < expected:
            at = next(i for i in range(len(written)) if written[i:i + len(nw)] == nw)
            misheard.append({"name": name, "heard": _heard_at(wpairs, at, len(nw)) or "(nothing)"})

    def kind(a: str | None, b: str | None) -> str:
        return "missed" if b is None else "added" if a is None else "merged" if merged_sound(a, b) else "changed"
    wer_firm = firm / len(ref) if ref else (0.0 if not hyp else 1.0)
    return {"expected": vo, "heard": heard, "wer": round(total / len(ref) if ref else wer_firm, 3),
            "wer_firm": round(wer_firm, 3), "flagged": wer_firm > threshold or bool(misheard), "names": misheard,
            "differences": [{"expected": a or "", "heard": b or "", "kind": kind(a, b)} for a, b in diffs],
            "listen": [f"{a} / {b}" for a, b in soft]}


def scene_words(words: list[dict], scenes: list[dict]) -> dict[str, list[dict]]:
    """Each heard word goes to the scene holding its midpoint (timeline.json times); a word before the first
    scene or past the last goes to that scene."""
    out: dict[str, list[dict]] = {sc["id"]: [] for sc in scenes}
    for w in words:
        mid = (w["start"] + w["end"]) / 2
        sc = next((sc for sc in scenes if sc["start"] <= mid < sc["end"]), scenes[0] if mid < scenes[0]["start"] else scenes[-1])
        out[sc["id"]].append(w)
    return out


def transcript_report(board: dict, tl: dict, words: list[dict], threshold: float, model: str, language: str | None) -> dict:
    pron, names = board.get("pronounce"), product_names(board)
    vo = {s["id"]: (s.get("vo") or "").strip() for s in board["scenes"]}
    heard = scene_words(words, tl["scenes"])
    scenes, misheard = [], []
    for sc in tl["scenes"]:
        text = " ".join(w["text"] for w in heard[sc["id"]]).strip()
        row = {"id": sc["id"], "start": sc["start"], "end": sc["end"]}
        if not vo.get(sc["id"]):  # a silent scene: nothing to compare
            scenes.append({**row, "expected": "", "heard": text, "wer": None, "wer_firm": None, "flagged": False,
                           "names": [], "differences": [], "listen": []})
            continue
        res = compare_scene(vo[sc["id"]], text, pron, names, threshold)
        for n in res["names"]:
            fix = (f"the respelling {pron[n['name']]!r} still comes out wrong: try another, then re-run voice"
                   if n["name"] in (pron or {}) else
                   f"add \"pronounce\": {{\"{n['name']}\": \"<how it is said>\"}} to storyboard.json, then re-run voice")
            misheard.append({"scene": sc["id"], "name": n["name"], "heard": n["heard"], "fix": fix})
        scenes.append({**row, **res})
    return {"engine": "faster-whisper (free, local)", "model": model, "language": language, "threshold": threshold,
            "flagged": [s["id"] for s in scenes if s["flagged"]], "names": misheard, "scenes": scenes, "words": words}


def whisper_language(voice_name: str | None) -> str | None:
    """"en-US-AndrewNeural" → "en"; None lets whisper detect the language."""
    m = re.match(r"([a-z]{2,3})-", voice_name or "")
    return m.group(1) if m else None


def default_model(language: str | None) -> str:
    """small.en for English, small otherwise (free, local). In a real run base.en heard "IDD" as "ID de-" where
    small.en heard it right; an English-only .en model can't transcribe another language."""
    return "small.en" if language == "en" else "small"


def whisper_words(wav: Path, model: str, language: str | None) -> list[dict]:
    """Word timings from faster-whisper, run locally on the CPU. Never prime it with the script (no initial
    prompt, no hotwords): a primed model "hears" the right product name and hides the very mistake checked for."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise KitError("the faster_whisper module is not importable", WHISPER_FIX) from None
    try:
        m = WhisperModel(model, device="cpu", compute_type="int8")
    except Exception as e:  # no network for the first download, an unknown model name, a broken cache
        raise KitError(f"could not load the whisper model {model!r}: {str(e)[-300:]}",
                       "the model downloads once from Hugging Face (free, no account): connect to the network and re-run, "
                       "or pass --model with a model already downloaded (for example base.en)") from None
    try:
        segments, _ = m.transcribe(str(wav), language=language, word_timestamps=True, condition_on_previous_text=False)
        return [{"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
                for seg in segments for w in (seg.words or []) if w.word.strip()]
    except Exception as e:
        raise KitError(f"transcription failed: {str(e)[-300:]}", "re-run the voice step to rewrite voice.wav, then re-run") from None


def cmd_transcribe(d: Path, model: str | None, threshold: float) -> tuple[dict, int]:
    d = d.resolve()
    if not 0 < threshold < 1:
        raise KitError(f"threshold {threshold} is not between 0 and 1", "pass a word error rate like --threshold 0.15")
    board = load_board(d)
    tl = read_json(d / "timeline.json", "run the voice step first")
    if not tl.get("voice"):
        raise KitError("timeline.json comes from a --silent run: there is no voice to transcribe",
                       "run the voice step without --silent first")
    if [s["id"] for s in board["scenes"]] != [s.get("id") for s in tl.get("scenes") or [] if isinstance(s, dict)]:
        raise KitError("timeline.json does not match storyboard.json (the scene ids differ)", "re-run the voice step")
    wav = d / "voice.wav"
    if not wav.exists():
        raise KitError("voice.wav not found", "run the voice step first")
    language = whisper_language(tl["voice"].get("name"))
    model = model or default_model(language)
    report = transcript_report(board, tl, whisper_words(wav, model, language), threshold, model, language)
    out = d / "out"
    out.mkdir(exist_ok=True)
    (out / "transcript.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for n in report["names"]:
        print(f"warning: scene {n['scene']}: {n['name']!r} was heard as {n['heard']!r}; {n['fix']}", file=sys.stderr)
    flagged = [s for s in report["scenes"] if s["flagged"]]
    return ({"ok": not flagged, "model": model, "language": language, "threshold": threshold, "names": report["names"],
             "flagged": [{k: s[k] for k in ("id", "wer_firm", "expected", "heard", "listen")} for s in flagged],
             "listen": {s["id"]: s["listen"] for s in report["scenes"] if s["listen"]},
             "report": str(out / "transcript.json")}, 2 if flagged else 0)


def cmd_x(d: Path) -> dict:
    """Downscale the rendered vertical/landscape cuts to X's 720p limits (no re-render)."""
    d = d.resolve()
    ffmpeg = tool("ffmpeg")
    if not ffmpeg:
        raise KitError("ffmpeg missing", "install ffmpeg or set FFMPEG")
    made = []
    for name, (src, w, h) in X_FORMATS.items():
        source = d / "out" / f"{src}.mp4"
        if not source.exists():
            continue
        dest, tmp = d / "out" / f"{name}.mp4", d / "out" / f".{name}.partial.mp4"
        try:
            run([ffmpeg, "-v", "error", "-y", "-i", str(source), "-vf", f"scale={w}:{h}:flags=lanczos", "-c:v", "libx264",
                 "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", "21", "-maxrate", "6M", "-bufsize", "12M", "-g", "30",
                 "-keyint_min", "30", "-sc_threshold", "0", "-c:a", "copy", "-movflags", "+faststart", str(tmp)], f"encoding {name}")
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        tmp.replace(dest)
        made.append({"format": name, "file": str(dest), "size": f"{w}x{h}"})
    if not made:
        raise KitError("no out/vertical.mp4 or out/landscape.mp4 to downscale", "run `render` first")
    return {"ok": True, "outputs": made}


GITIGNORE = "# marketing-video: large, regenerable files; the plan files stay committable\naudio/\nout/\nwork/\nvoice.wav\n"


# The skill's five beats (references/strategy.md), empty: `voice` refuses the TODOs and blank vo lines until the
# script is written, and `check` warns while scenes.html still holds a TODO.
SKELETON_BOARD = {
    "title": "TODO: the video's working title",
    "intent": "TODO: launch | release | promo | evergreen",
    "voice": {"name": DEFAULT_VOICE, "rate": "+8%"},
    "scenes": [{"id": b, "beat": b, "vo": "", "min": 2.0} for b in ("before", "break", "climb", "turn", "land")],
}
STAGE_OPEN, STAGE_CLOSE = '<main id="stage">', "</main>"


def skeleton_board_text() -> str:
    head = {k: v for k, v in SKELETON_BOARD.items() if k != "scenes"}
    lines = [f"  {json.dumps(k)}: {json.dumps(v)}," for k, v in head.items()]
    scenes = ",\n".join(f"    {json.dumps(s)}" for s in SKELETON_BOARD["scenes"])
    return "{\n" + "\n".join(lines) + '\n  "scenes": [\n' + scenes + "\n  ]\n}\n"


def skeleton_scenes(board: dict) -> str:
    """The template's head, style and runtime around one empty TODO section per storyboard scene. The example's
    stage (its Acme sections and comment) is dropped, so the CSS and runtime have one source: the template."""
    text = (TEMPLATE / "scenes.html").read_text(encoding="utf-8")
    start, end = text.find(STAGE_OPEN), text.find(STAGE_CLOSE)
    if start < 0 or end < start:
        raise KitError(f"assets/template/scenes.html has no {STAGE_OPEN} … {STAGE_CLOSE} block",
                       "restore the template from the skill, or run `mvideo.py init <dir> --example`")
    sections = "".join(f'  <section data-scene="{s["id"]}">\n    <div class="big">TODO: scene {s["id"]}</div>\n  </section>\n'
                       for s in board["scenes"])
    note = ("  <!-- TODO: one <section data-scene=\"ID\"> per storyboard.json scene, same ids in the same order\n"
            "       (SKILL.md Step 5 rewrites these from the final storyboard). -->\n")
    return text[:start] + STAGE_OPEN + "\n" + note + sections + text[end:]


def cmd_init(d: Path, example: bool = False) -> dict:
    """Write scenes.html, storyboard.json and .gitignore into d, keeping any that exist. By default a TODO skeleton:
    the five beats, and one section per storyboard.json scene, so a storyboard written before init (Step 4) gives
    its own ids. --example copies the fictional Acme sample byte for byte."""
    d = d.resolve()
    d.mkdir(parents=True, exist_ok=True)
    made = []
    for name in ("storyboard.json", "scenes.html", ".gitignore"):
        dest = d / name
        if dest.exists():
            continue
        if name == ".gitignore":
            dest.write_text(GITIGNORE, encoding="utf-8")
        elif example:
            shutil.copyfile(TEMPLATE / name, dest)
        elif name == "storyboard.json":
            dest.write_text(skeleton_board_text(), encoding="utf-8")
        else:
            dest.write_text(skeleton_scenes(load_board(d)), encoding="utf-8")
        made.append(name)
    made.sort(key=("scenes.html", "storyboard.json", ".gitignore").index)
    kept = [n for n in ("scenes.html", "storyboard.json", ".gitignore") if n not in made]
    return {"ok": True, "dir": str(d), "created": made, "kept": kept}


# ---- context: what a product repo holds (read-only, deterministic, no network) ----

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".build", "Pods", "vendor",
             ".next", ".dart_tool", "DerivedData", "target", ".gradle", "coverage", ".cache"}
CONTEXT_MAX_FILES = 20000
CONTEXT_LIST_CAP = 30
CONTEXT_MAX_LINE = 4000  # longer lines are minified bundles or junk: skipped, which also bounds regex time
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
FONT_EXT = {".woff2", ".woff", ".ttf", ".otf"}
STORE_FILES = {"name.txt", "title.txt", "subtitle.txt", "description.txt", "full_description.txt",
               "short_description.txt", "keywords.txt", "promotional_text.txt", "release_notes.txt"}
STORE_LINK_FILES = {"marketing_url.txt", "support_url.txt", "privacy_url.txt"}
STORE_DIR_RE = re.compile(r"(?i)(^|/)(fastlane|metadata|store|listing|app-store|play)(/|$)")
SHOT_DIR_RE = re.compile(r"(?i)(^|/)(screenshots?|screens|store|fastlane|metadata|promo|marketing)(/|$)")
MOCK_DIR_RE = re.compile(r"(?i)mock|illustration|drawing|concept")
PROJECT_MARKERS = ("package.json", "pyproject.toml", "Cargo.toml", "pubspec.yaml", "go.mod", "Makefile", "index.html")
# what makes a subfolder a product of its own (an app in a monorepo): a manifest or a store kit, never a README,
# an index.html or a Makefile, which docs/ and website/ folders carry too
PRODUCT_MANIFESTS = ("package.json", "pyproject.toml", "Cargo.toml", "pubspec.yaml", "go.mod", "Package.swift",
                     "setup.py", "composer.json", "Gemfile")
PAGE_DIRS = ("website", "website-src", "site", "landing", "www", "web", "docs", "public", "page", "homepage")
PAGE_FILES = ("index.html", "landing.html", "home.html")
# a page built from a template (Jinja, Nunjucks, Handlebars, Liquid, Astro, Vue, Svelte …): an index/landing/home
# template in a site folder or a templates/layouts/pages folder, at most 3 folders deep
TEMPLATE_EXT = (".j2", ".jinja", ".jinja2", ".njk", ".hbs", ".handlebars", ".liquid", ".mustache", ".ejs", ".pug",
                ".astro", ".vue", ".svelte")
TEMPLATE_DIR_RE = re.compile(r"(?i)(^|[-_.])(templates?|layouts?|pages)$")
# folders whose index/landing/home template is never the product's page: components, tests and fixtures,
# examples, e-mail templates, vendored code, GitHub issue and PR templates
NOT_PAGE_DIRS = {"components", "component", "tests", "test", "__tests__", "fixtures", "fixture", "spec", "specs", "e2e",
                 "examples", "example", "emails", "email", "mail", "mails", "third_party", "third-party", ".github"}
# CSS keyword values a `--font-<role>` property can hold that are not a family (`--font-heading: bold`)
FONT_KEYWORDS = {"normal", "bold", "bolder", "lighter", "italic", "oblique", "auto", "none", "swap", "block",
                 "fallback", "optional", "small-caps", "all-small-caps", "condensed", "expanded", "medium", "small",
                 "large", "smaller", "larger", "x-small", "x-large", "xx-small", "xx-large", "revert", "revert-layer"}
AGENT_RULE_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".github/copilot-instructions.md",
                    "CONTRIBUTING.md")
BRAND_DOC_RE = re.compile(r"(?i)(^|/)(brand[^/]*|design|style-?guide[^/]*)\.(md|html)$")
ICON_RE = re.compile(r"(?i)(AppIcon[^/]*\.appiconset/|/mipmap-[^/]+/ic_launcher[^/]*\.png$|(^|/)favicon[^/]*\.(svg|png|ico)$"
                     r"|(^|/)(logo|icon|mark)([-_.][^/]*)?\.(svg|png)$)")
COLOR_NAME_RE = re.compile(r"(?i)(accent|primary|brand|secondary|bg|background|fg|foreground|surface|text|ink|tint)")
# every quantifier is bounded and lines are length-capped: no regex here can go quadratic on hostile text
CSS_VAR_RE = re.compile(r"(--[\w-]{1,64})\s{0,8}:\s{0,8}(#[0-9a-fA-F]{3,8})\b")
KV_HEX_RE = re.compile(r"""['"]?([A-Za-z][\w-]{0,63})['"]?\s{0,8}:\s{0,8}['"](#[0-9a-fA-F]{3,8})['"]""")
XML_COLOR_RE = re.compile(r'<color\s{1,8}name="([^"]{1,64})"\s{0,8}>\s{0,8}(#[0-9a-fA-F]{3,8})\s{0,8}<')
FONT_DECL_RE = re.compile(r"(?i)(?:font-family|--[\w-]{0,40}?(?:font|sans|serif|mono)"
                          r"(?:-(?:family|display|body|heading|headings|title|text|ui|base|primary|secondary|sans|serif|mono"
                          r"|code|brand|accent))?)\s{0,8}:\s{0,8}([^;{}]{1,200})")
FONT_GENERIC = {"serif", "sans-serif", "monospace", "system-ui", "cursive", "fantasy", "inherit", "initial", "unset",
                "emoji", "math", "fangsong", "ui-monospace", "ui-sans-serif", "ui-serif", "-apple-system",
                "blinkmacsystemfont", "sfmono-regular"}
# fonts that system stacks (Bootstrap, GitHub, Tailwind preflight) list after their system keyword
FONT_SYSTEM = {"segoe ui", "helvetica neue", "helvetica", "arial", "noto sans", "liberation sans", "ubuntu",
               "cantarell", "oxygen", "oxygen-sans", "droid sans", "apple color emoji", "segoe ui emoji",
               "segoe ui symbol", "noto color emoji", "sf pro text", "sf pro display", "menlo", "monaco", "consolas",
               "courier new", "courier", "liberation mono", "dejavu sans mono", "times new roman",
               "times", "georgia", "roboto", "sf mono"}
# folders that are never a product of their own when they sit in the git root or in a product folder (a docs
# site's package.json, a Jekyll Gemfile, the platform halves of one app); elsewhere (apps/site) the name is free
NEVER_PRODUCT_DIRS = {"docs", "doc", "website", "website-src", "site", "landing", "www", "public", "page", "homepage",
                      "ios", "android", "macos", "windows", "linux", "iosapp", "androidapp", "buildsrc", "build-logic"}
# a brand-kit table row: "| Accent | `#00ff41` | …" -> ("Accent", "#00ff41")
MD_HEX_RE = re.compile(r"^\W{0,10}([A-Za-z][\w /-]{0,40}?)\s{0,20}[|:*`-]{1,10}\s{0,20}`?(#[0-9a-fA-F]{6})\b")
LINK_CSS_RE = re.compile(r"""<link\b[^>]{0,300}?href=["']([^"'#?]{1,200}\.css)(?:[?#][^"']{0,100})?["']""", re.I)
DOC_RE = re.compile(r"(?i)^(readme|changelog|spec|values|architecture|history|features|faq)[^/]*\.(md|txt|rst)$")
STORE_URL_RE = re.compile(r"https://(?:apps\.apple\.com/[^\s)\"'>]{1,200}|play\.google\.com/store/apps/details\?id=[\w.]{1,100}"
                          r"|chromewebstore\.google\.com/[^\s)\"'>]{1,200}|marketplace\.visualstudio\.com/items\?itemName=[\w.-]{1,100})")
APPROVED_RE = re.compile(r"(?im)^\W{0,6}Approved\W{0,6}:\W{0,4}(.*)$")
NOT_APPROVED_RE = re.compile(r"(?i)^\(?\s*(pending|no\b|not\b|tbd|todo|waiting|none|-|$)")


def _git(root: Path, *args: str) -> str | None:
    git = shutil.which("git")  # not the GIT variable: a read-only scan runs only the system git
    if not git:
        return None
    try:
        r = subprocess.run([git, "-C", str(root), "-c", "core.fsmonitor=false", *args], capture_output=True,
                           text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _repo_files(root: Path, is_git: bool) -> tuple[list[str], bool]:
    """Relative POSIX paths, sorted; tracked + untracked-but-not-ignored when git is there."""
    files: list[str] = []
    out = _git(root, "ls-files", "-z", "-co", "--exclude-standard") if is_git else None
    if out is not None:
        files = [f for f in out.split("\0") if f and not any(p in SKIP_DIRS for p in f.split("/")[:-1])]
    else:
        for dirpath, dirnames, names in os.walk(root):  # followlinks=False: a linked folder is never entered
            dirnames[:] = sorted(n for n in dirnames if n not in SKIP_DIRS)
            rel = Path(dirpath).relative_to(root)
            files += [(rel / n).as_posix() for n in names]
            if len(files) > CONTEXT_MAX_FILES:
                break
    files = sorted(set(files))
    truncated = len(files) > CONTEXT_MAX_FILES  # before the link filter, so a dropped link can't hide a cut
    files = _inside_only(root, files[:CONTEXT_MAX_FILES])  # a link out of the repo is never listed, so never opened
    return files, truncated


def _inside(root: Path, rel: str) -> bool:
    try:
        return (root / rel).resolve().is_relative_to(root)
    except (OSError, RuntimeError, ValueError):  # a symlink loop raises RuntimeError on Python < 3.13
        return False


def _inside_only(root: Path, files: list[str]) -> list[str]:
    """Drop paths that reach outside root through a link. Resolves once per folder (cached), and a file itself
    only when it is a link, so 20,000 files cost a few hundred resolves, not 20,000."""
    folder_ok: dict[str, bool] = {}
    out = []
    for f in files:
        d = _dir(f)
        if d not in folder_ok:
            folder_ok[d] = _inside(root, d) if d else True
        if folder_ok[d] and (not os.path.islink(root / f) or _inside(root, f)):
            out.append(f)
    return out


def _read(root: Path, rel: str, limit: int = 400_000) -> str:
    """A regular file inside root, never through a link (last component or any parent), at most `limit` bytes."""
    try:
        p = root / rel
        if p.is_symlink() or not p.resolve().is_relative_to(root) or not p.is_file() or p.stat().st_size > limit:
            return ""
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as fh:
            return fh.read(limit).decode("utf-8", errors="replace")
    except (OSError, ValueError, RuntimeError):
        return ""


def _lines(root: Path, rel: str):
    for ln, line in enumerate(_read(root, rel).splitlines(), 1):
        if len(line) <= CONTEXT_MAX_LINE:
            yield ln, line


def _https(remote: str | None) -> str | None:
    """The web URL of a git remote: scheme, host and path only (no user, password, token, port, query or fragment)."""
    if not remote:
        return None
    remote = remote.strip()
    m = re.match(r"^[\w.-]+@([\w.-]+):(?!//)(.+)$", remote)  # scp-like: user at host, colon, owner/repo.git
    host, path = (m.group(1), m.group(2)) if m else (None, None)
    if not m:
        try:
            u = urllib.parse.urlsplit(remote)
        except ValueError:
            return None
        if u.scheme not in ("http", "https", "ssh", "git", "git+ssh") or not u.hostname:
            return None
        host, path = u.hostname, u.path
    path = re.sub(r"\.git/?$", "", path.strip("/"))
    if not path or not re.fullmatch(r"[\w.~/-]+", path):
        return None
    return f"https://{host}/{path}"


def _hex(c: str, argb: bool = False) -> str:
    """Lower-case CSS hex. Android's #AARRGGBB / #ARGB become CSS #rrggbb, or #rrggbbaa when not opaque."""
    c = c.lower()
    if argb and len(c) == 5:  # #ARGB -> #AARRGGBB
        c = "#" + "".join(ch * 2 for ch in c[1:])
    if argb and len(c) == 9:
        a, rgb = c[1:3], c[3:]
        c = "#" + rgb + ("" if a == "ff" else a)
    return "#" + "".join(ch * 2 for ch in c[1:]) if len(c) == 4 else c


def _colorset(text: str) -> str | None:
    try:
        comps = json.loads(text)["colors"][0]["color"]["components"]
        rgb = []
        for k in ("red", "green", "blue"):
            v = str(comps[k]).strip()
            if v.lower().startswith("0x"):
                n = int(v, 16)
            else:
                x = float(v)
                if x != x or x in (float("inf"), float("-inf")):
                    return None
                n = round(x * 255) if ("." in v or x <= 1) else int(x)
            rgb.append(max(0, min(255, n)))
        return "#{:02x}{:02x}{:02x}".format(*rgb)
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, AttributeError):
        return None


def _version(root: Path, files: set[str]) -> dict | None:
    def first(pat: str, t: str) -> str | None:
        m = re.search(pat, t)
        return m.group(1) if m else None

    def pkg(t: str) -> str | None:
        j = json.loads(t)
        return j.get("version") if isinstance(j, dict) else None
    probes = [("package.json", pkg),
              ("pyproject.toml", lambda t: first(r'(?m)^version\s{0,8}=\s{0,8}"([^"]{1,40})"', t)),
              ("Cargo.toml", lambda t: first(r'(?m)^version\s{0,8}=\s{0,8}"([^"]{1,40})"', t)),
              ("pubspec.yaml", lambda t: first(r"(?m)^version:\s{0,8}([^\s#]{1,40})", t)),
              ("VERSION", lambda t: t.strip().splitlines()[0][:40] if t.strip() else None)]
    for name, get in probes:
        if name in files:
            try:
                v = get(_read(root, name))
            except (ValueError, AttributeError, TypeError):
                v = None
            if v:
                return {"value": str(v), "source": name}
    for f in sorted(files):
        if f.endswith("Info.plist") and f.count("/") <= 2:  # the app's own, never a vendored or fixture app's
            v = first(r"<key>CFBundleShortVersionString</key>\s{0,40}<string>([^<$]{1,40})</string>", _read(root, f))
            if v:
                return {"value": v, "source": f}
    return None


def _dir(f: str) -> str:
    return f.rsplit("/", 1)[0] if "/" in f else ""


def _template_page(f: str) -> bool:
    """An index/landing/home page template (`landing.html.j2`, `pages/index.astro`) in a site or templates folder."""
    name = f.rsplit("/", 1)[-1].lower()
    parts = f.split("/")[:-1]
    in_tpl = any(TEMPLATE_DIR_RE.search(p) for p in parts)
    if any(p.lower() in NOT_PAGE_DIRS for p in parts):
        return False
    if not (name.endswith(TEMPLATE_EXT) or (in_tpl and name.endswith(".html"))) or len(parts) > 3 \
            or name.split(".", 1)[0] not in ("index", "landing", "home"):
        return False
    return not parts or parts[0] in PAGE_DIRS or in_tpl


def _font_license(font: str, files: list[str]) -> str | None:
    """A licence next to the font, else in its parent folder; the repo's own root licence never counts for a font
    that lives in a subfolder."""
    lic_re = re.compile(r"(?i)^(ofl|license|licence|copying)[^/]*$")
    d = _dir(font)
    dirs = [d] + ([_dir(d)] if d and _dir(d) else [])
    for folder in dirs:
        hits = sorted((g for g in files if _dir(g) == folder and lic_re.match(g.rsplit("/", 1)[-1])),
                      key=lambda g: (not g.rsplit("/", 1)[-1].lower().startswith("ofl"), g))
        if hits:
            return hits[0]
    return None


def _font_family(value: str) -> str | None:
    """The family a CSS font stack asks for. A stack that starts with a system keyword (system-ui, -apple-system,
    ui-sans-serif: Bootstrap, GitHub, Tailwind preflight) is a system stack: its system fonts are skipped and only a
    brand family listed after them counts. Any other stack gives its first named family, whatever it is: a page
    that asks for Georgia or Roboto first chose it."""
    parts = [p.strip().strip("'\"").strip() for p in re.sub(r"(?i)!\s*important", "", value).split(",")]
    named = [p for p in parts if p and not p.startswith(("var(", "#", "calc("))]
    system_stack = bool(named) and named[0].lower() in FONT_GENERIC
    for fam in parts:
        low = fam.lower()
        if not fam or fam[0].isdigit() or fam.startswith(("var(", "#", "calc(")) or low in FONT_GENERIC \
                or low in FONT_KEYWORDS:
            continue
        if system_stack and low in FONT_SYSTEM:
            continue
        if re.fullmatch(r"[A-Za-z][\w .-]{0,60}", fam):
            return fam
    return None


def _approved(brief: str) -> bool:
    m = APPROVED_RE.search(brief)
    return bool(m) and not NOT_APPROVED_RE.match(m.group(1).strip().strip("*_`"))


def _has_product_marker(d: Path) -> bool:
    """A manifest, a store kit or an Xcode project. For Gradle the settings file marks the build (a bare
    app/build.gradle is a module of the Android project above it, not a product)."""
    try:
        if any((d / m).is_file() for m in PRODUCT_MANIFESTS):
            return True
        if any((d / s).is_file() for s in ("settings.gradle", "settings.gradle.kts")):
            return True
        return (d / "fastlane").is_dir() or any(p.suffix == ".xcodeproj" and p.is_dir() for p in d.iterdir())
    except OSError:
        return False


def _product_root(start: Path, repo: Path) -> Path:
    """The product a start folder belongs to. A docs, site or platform folder (and anything below it) belongs to
    the git root or to the product folder it sits in; any other folder belongs to the nearest folder at or above it
    with a product marker (an app in a monorepo), and to the git root when there is none."""
    if start == repo or not start.is_relative_to(repo):
        return repo
    parts = start.relative_to(repo).parts
    for i, name in enumerate(parts):
        parent = repo.joinpath(*parts[:i])
        if name.lower() in NEVER_PRODUCT_DIRS and (parent == repo or _has_product_marker(parent)):
            return parent
    for i in range(len(parts), 0, -1):  # the nearest folder with a marker: apps/web/src belongs to apps/web
        cand = repo.joinpath(*parts[:i])
        if _has_product_marker(cand):
            return cand
    return repo


def cmd_context(start: Path) -> dict:
    start = start.resolve()
    if not start.is_dir():
        raise KitError(f"{start} is not a folder", "run `context` from the product's repo, or pass its path")
    top = _git(start, "rev-parse", "--show-toplevel")
    is_git = bool(top and top.strip())
    repo = Path(top.strip()).resolve() if is_git else start
    # the product root: the nearest folder at or above the start that is a product of its own (an app in a
    # monorepo, a fixture inside another repo), else the git root. Everything below is relative to it; agent rules
    # come from every level.
    root = _product_root(start, repo)
    files, truncated = _repo_files(root, is_git)
    fset = set(files)
    markers = [f for f in files if "/" not in f and (DOC_RE.match(f) or f in PROJECT_MARKERS)]
    markers += [f for f in files if f.startswith(("fastlane/", "metadata/")) or f.endswith(".xcodeproj/project.pbxproj")][:1]
    if not is_git and not markers:
        return {"ok": True, "repo": None, "git": False, "note": "not a repo: no git and no project files here, so the "
                "flow is unchanged (sources come from the user and the live page)", "files_scanned": len(files)}

    # agent rules: the product root's, then every folder up to the repo root (paths relative to the product root)
    rules = [f for f in AGENT_RULE_FILES if f in fset]
    level = root
    while level != repo and repo in level.parents:
        level = level.parent
        for name in AGENT_RULE_FILES:
            p = level / name
            if p.is_file() and not p.is_symlink():
                rules.append(os.path.relpath(p, root))
    # store listing text, per locale folder (a store-looking folder, or two store files side by side)
    store: dict[str, dict] = {}
    links: list[dict] = []
    for f in files:
        parent, name = (_dir(f), f.rsplit("/", 1)[-1])
        if name in STORE_FILES:
            entry = store.setdefault(parent, {"dir": parent, "locale": parent.rsplit("/", 1)[-1], "files": []})
            entry["files"].append(name)
        elif name in STORE_LINK_FILES and (url := _read(root, f, 2000).strip()).startswith(("https://", "http://")):
            links.append({"kind": name[:-4], "url": url.split()[0], "source": f})
    store = {k: v for k, v in store.items() if STORE_DIR_RE.search(k) or len(v["files"]) >= 2}
    # screenshot folders (images grouped by folder); SVG, mock-up or illustration folders flagged
    shots: dict[str, dict] = {}
    for f in files:
        parent = _dir(f)
        if Path(f).suffix.lower() in IMAGE_EXT and SHOT_DIR_RE.search(parent) and not ICON_RE.search(f):
            s = shots.setdefault(parent, {"dir": parent, "images": 0, "svg": 0})
            s["images"] += 1
            s["svg"] += f.lower().endswith(".svg")
    for s in shots.values():
        s["possibly_mockup"] = bool(s["svg"]) or bool(MOCK_DIR_RE.search(s["dir"]))
    # page source in the repo (built pages first, then page templates), and the local stylesheets it links
    page = [f for f in files if f in PAGE_FILES or (f.split("/")[0] in PAGE_DIRS and f.endswith(PAGE_FILES)
                                                    and f.count("/") <= 2)]
    templates = sorted((f for f in files if f not in page and _template_page(f)), key=lambda f: (f.count("/"), f))
    page += templates
    linked: list[str] = []
    for f in page:
        for href in LINK_CSS_RE.findall(_read(root, f)):
            if "://" in href or href.startswith("//"):
                continue
            # "/css/x.css" is relative to the site's top: the page's top folder (website/), else the product root
            top = f.split("/")[0] if "/" in f else ""
            path = href.lstrip("/")
            cands = ([f"{top}/{path}", path] if top else [path]) if href.startswith("/") else [f"{_dir(f)}/{href}"]
            if f in templates:  # the build copies it elsewhere (assets/landing.css): the one beside the template leads
                cands.append(f"{_dir(f)}/{href.rsplit('/', 1)[-1]}")
            for cand in cands:
                css = os.path.normpath(cand).replace(os.sep, "/").lstrip("/")
                if css in fset and css not in linked:
                    linked.append(css)
                    break
    # a stylesheet beside a page template counts like a linked one (the build copies it elsewhere): template by
    # template in page order, so the leading page's own stylesheets come first; at most 8 in all
    beside: list[str] = []
    for t in templates:
        beside += sorted(f for f in files if f not in linked and f not in beside and f.lower().endswith((".css", ".scss"))
                         and _dir(f) == _dir(t))
    linked += beside[:8]
    brand_docs = [f for f in files if BRAND_DOC_RE.search(f) and f.count("/") <= 2]
    # brand: the page, its stylesheets and the brand docs come first and give every hex custom property and the
    # font families; elsewhere only names that read like a brand role count
    icons = sorted({re.sub(r"(AppIcon[^/]*\.appiconset)/.*", r"\1", f) for f in files if ICON_RE.search(f)})
    first = page + [f for f in linked if f not in page] + [f for f in brand_docs if f not in page and f not in linked]
    first_set = set(first)
    # files near a page: its site folder (website/…); for a template, only its own folder (not all of scripts/)
    page_dirs = tuple({(_dir(f) if f in templates else f.split("/")[0]) + "/" for f in page if "/" in f})
    near = [f for f in files if f not in first_set and page_dirs and f.startswith(page_dirs)]
    near_set = set(near)
    colors: list[dict] = []
    families: list[dict] = []
    for f in first + near + [f for f in files if f not in first_set and f not in near_set]:
        low = f.lower()
        if low.endswith(".colorset/contents.json"):
            hexv = _colorset(_read(root, f, 50_000))
            if hexv:
                colors.append({"name": f.split("/")[-2][:-9], "value": hexv, "source": f})
            continue
        argb = False
        if low.endswith("colors.xml"):
            pats, argb = [XML_COLOR_RE], True
        elif re.search(r"(^|/)tailwind\.config\.(js|cjs|mjs|ts)$", low) or low.endswith(("theme.json", "tokens.json")):
            pats = [KV_HEX_RE]
        elif low.endswith((".css", ".scss", ".html")) and (f.count("/") <= 3 or f in first_set or f in near_set):
            pats = [CSS_VAR_RE]
        elif f in first_set and low.endswith(".md"):
            pats = [MD_HEX_RE]
        else:
            continue
        for ln, line in _lines(root, f):
            for pat in pats:
                for name, val in pat.findall(line):
                    if f in first_set or COLOR_NAME_RE.search(name):
                        colors.append({"name": name.strip(), "value": _hex(val, argb), "source": f"{f}:{ln}"})
            if f in first_set and not low.endswith(".md"):
                for m in FONT_DECL_RE.finditer(line):
                    fam = _font_family(m.group(1))
                    if fam:
                        families.append({"family": fam, "source": f"{f}:{ln}"})
    seen, uniq = set(), []
    for c in colors:
        if (c["name"], c["value"]) not in seen:
            seen.add((c["name"], c["value"]))
            uniq.append(c)
    fams, seen_f = [], set()
    for x in families:
        if x["family"].lower() not in seen_f:
            seen_f.add(x["family"].lower())
            fams.append(x)
    fonts = [{"file": f, "license": _font_license(f, files)} for f in files if Path(f).suffix.lower() in FONT_EXT]
    # release context. In a subfolder product the tag and the remote belong to the enclosing repo: reported apart,
    # so a fixture or an app inside another repo never borrows that repo's version or URL as its own
    tag = _git(root, "describe", "--tags", "--abbrev=0") if is_git else None
    tag = tag.strip() if tag else None
    changelog = [f for f in files if "/" not in f and f.lower().startswith(("changelog", "history", "releases"))]
    # links
    remote = _git(root, "remote", "get-url", "origin") if is_git else None
    remote = _https(remote.strip() if remote else None)
    own = root == repo
    pj = {}
    if "package.json" in fset:
        try:
            pj = json.loads(_read(root, "package.json"))
        except ValueError:
            pj = {}
        if not isinstance(pj, dict):
            pj = {}
        if isinstance(pj.get("homepage"), str) and pj["homepage"].startswith(("https://", "http://")):
            links.append({"kind": "homepage", "url": pj["homepage"], "source": "package.json"})
    for name in ("pyproject.toml", "Cargo.toml"):
        for m in re.finditer(r'(?mi)^(homepage|documentation|repository)\s{0,8}=\s{0,8}"(https?://[^"]{1,300})"',
                             _read(root, name)):
            links.append({"kind": m.group(1).lower(), "url": m.group(2), "source": name})
    for f in [f for f in files if "/" not in f and f.lower().startswith("readme")]:
        for ln, line in _lines(root, f):
            for url in STORE_URL_RE.findall(line):
                links.append({"kind": "store", "url": url, "source": f"{f}:{ln}"})
    # docs, how to run, earlier runs
    docs = [f for f in files if "/" not in f and DOC_RE.match(f)]
    docs += [f for f in files if f.startswith("docs/") and f.endswith(".md") and f.count("/") == 1]
    scripts = pj.get("scripts")
    run_how = [f"npm run {k}" for k in sorted(scripts)] if isinstance(scripts, dict) else []
    if "Makefile" in fset:
        run_how += [f"make {t}" for t in re.findall(r"(?m)^([A-Za-z][\w-]{0,40}):(?!=)", _read(root, "Makefile"))]
    runs = []
    for f in files:
        m = re.match(r"^marketing-video/([^/]+)/brief\.md$", f)
        if m:
            d = f"marketing-video/{m.group(1)}"
            runs.append({"dir": d, "approved": _approved(_read(root, f)), "has_publish": f"{d}/PUBLISH.md" in fset,
                         "has_facts": f"{d}/product-facts.md" in fset})

    def cap(xs: list) -> list:
        return xs[:CONTEXT_LIST_CAP]

    return {
        "ok": True, "repo": str(root), "git": is_git, "git_root": str(repo) if is_git else None,
        "files_scanned": len(files), "truncated": truncated,
        "project_base": str(root / "marketing-video"),
        "agent_rules": rules,
        "store_text": cap(sorted(store.values(), key=lambda e: e["dir"])),
        "screenshots": cap(sorted(shots.values(), key=lambda s: s["dir"])),
        "page_source": cap(page),
        "brand": {"icons": cap(icons), "colors": cap(uniq), "font_families": cap(fams), "docs": cap(brand_docs),
                  "fonts": cap(fonts)},
        "release": {"version": _version(root, fset), "latest_tag": tag if own else None, "changelog": changelog,
                    "git_root_tag": None if own else tag},
        "links": {"remote": remote if own else None, "git_root_remote": None if own else remote, "found": cap(links)},
        "docs": cap(docs),
        "run": cap(run_how),
        "earlier_runs": runs,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight")
    sub.add_parser("context").add_argument("dir", type=Path, nargs="?", default=Path("."))
    for name in ("init", "voice", "preview", "render", "x", "check", "transcribe"):
        sp = sub.add_parser(name)
        sp.add_argument("dir", type=Path)
        if name == "init":
            sp.add_argument("--example", action="store_true", help="copy the fictional Acme sample instead of the skeleton")
        if name == "voice":
            sp.add_argument("--voice")
            sp.add_argument("--rate")
            sp.add_argument("--silent", action="store_true")
        if name in ("preview", "render"):
            sp.add_argument("--format", default="vertical", choices=[*FORMATS, "all"])
            sp.add_argument("--chrome")
        if name == "preview":
            sp.add_argument("--no-guides", dest="guides", action="store_false", help="no safe-zone overlay")
        if name == "render":
            sp.add_argument("--music")
        if name == "transcribe":
            sp.add_argument("--model", help="faster-whisper model (default: small.en for an English voice, else small)")
            sp.add_argument("--threshold", type=float, default=WER_THRESHOLD, help="word error rate that flags a scene")
    a = ap.parse_args(argv)
    code = 0
    try:
        if a.cmd == "preflight":
            res = preflight()
        elif a.cmd == "context":
            res = cmd_context(a.dir)
        elif a.cmd == "init":
            res = cmd_init(a.dir, a.example)
        elif a.cmd == "voice":
            res = cmd_voice(a.dir, a.voice, a.rate, a.silent)
        elif a.cmd == "preview":
            res = cmd_preview(a.dir, a.format, a.chrome, a.guides)
        elif a.cmd == "render":
            res = cmd_render(a.dir, a.format, a.music, a.chrome)
        elif a.cmd == "x":
            res = cmd_x(a.dir)
        elif a.cmd == "transcribe":
            res, code = cmd_transcribe(a.dir, a.model, a.threshold)
        else:
            res, code = cmd_check(a.dir)
    except KitError as e:
        print(f"Error: {e}\nFix: {e.fix}", file=sys.stderr)
        return 1
    except OSError as e:  # unreadable or read-only folder, disk full
        print(f"Error: {e}\nFix: check that <dir> exists, is writable and has free space", file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
