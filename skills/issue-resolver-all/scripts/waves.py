#!/usr/bin/env python3
"""Plan dependency waves and parallel sessions from an issue-triage payload.

Prints one JSON object on stdout:

  plan mode (default)   reads the JSON that issue-triage writes
                        (.idd/triage.json): every wave, its sessions, and every
                        excluded issue; "saved-plan.json --text" prints a saved
                        plan again; --issues LIST narrows the plan to the
                        listed issues (the scope)
  wave mode (--wave K)  reads a plan saved from plan mode: wave K only, after
                        dropping issues that are closed and holding issues
                        whose blockers are not in --closed

The saved plan carries the dependency graph, so a wave is gated on the plan the
user saw, not on a triage file that may have changed since.

A wave is one dependency level: every blocker of a wave-K issue sits in an
earlier wave or outside the plan. Inside a wave, issues that share an affected
file (or a co-dependent pair) go to the same session, because two sessions that
edit one file produce a merge conflict. Sessions beyond --max-sessions are
packed into the least-loaded session.

With --issues LIST, only listed issues are planned ("--issues all" plans every
open issue). The other open issues are counted, not planned. Triage's blocked_by
is mostly shared-file ordering, and an unlisted issue is not worked in the run,
so an open blocker outside the list is not waited for: the plan names each
listed issue that runs ahead of one, and drops that edge from the saved graph so
the wave gate does not hold the issue. A listed number the payload does not
hold is excluded.

Exit codes: 0 ok, 2 usage error, 3 invalid triage payload.
Stdlib only. Issue titles are untrusted text: they are sanitized and only shown.
"""

from __future__ import annotations

import argparse
import json
import sys

RUNNABLE = ("ready", "stale", "blocked")
STATUS_REASON = {
    "unclear": "needs clarification; clarify it, or pass --include {n} to run it anyway",
    "maybe-fixed": "may already be fixed; close it, or pass --include {n} to run it anyway",
}
INCLUDABLE = tuple(STATUS_REASON)
NOT_FOUND = "not-found"
NOT_FOUND_REASON = (
    "not an open issue in the triage payload: closed, a pull request, or a wrong number"
)
MAX_SESSIONS_LIMIT = 8


class InputError(Exception):
    """The triage payload is unreadable or malformed."""


def fail(code: int, message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(code)


def clean_title(value: object) -> str:
    text = value if isinstance(value, str) else ""
    text = "".join(ch if ch.isprintable() else " " for ch in text)
    text = " ".join(text.split())
    return text[:60]


def int_list(value: object, field: str, number: int) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list) or any(
        isinstance(item, bool) or not isinstance(item, int) for item in value
    ):
        raise InputError(f"issue #{number}: '{field}' must be a list of issue numbers")
    return list(value)


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except FileNotFoundError:
        raise InputError(
            f"{path} does not exist. Run the issue-triage skill with 'update' first."
        ) from None
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(
            f"{path} is not readable JSON ({exc}). Re-run the issue-triage skill with 'update'."
        ) from None
    if not isinstance(payload, dict):
        raise InputError(f"{path} is not a JSON object. Re-run the issue-triage skill with 'update'.")
    if payload.get("mode") != "plan" and not isinstance(payload.get("issues"), list):
        raise InputError(
            f"{path} has no 'issues' list. Re-run the issue-triage skill with 'update'."
        )
    return payload


def parse_issues(payload: dict) -> dict[int, dict]:
    issues: dict[int, dict] = {}
    for entry in payload["issues"]:
        if not isinstance(entry, dict):
            raise InputError("every entry of 'issues' must be an object")
        number = entry.get("number")
        if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
            raise InputError(f"an issue has an invalid 'number': {number!r}")
        if number in issues:
            raise InputError(f"issue #{number} appears twice in 'issues'")
        files = entry.get("affected_files") or []
        if not isinstance(files, list) or any(not isinstance(f, str) for f in files):
            raise InputError(f"issue #{number}: 'affected_files' must be a list of paths")
        issues[number] = {
            "number": number,
            "title": clean_title(entry.get("title")),
            "status": entry.get("status") if isinstance(entry.get("status"), str) else "",
            "blocked_by": int_list(entry.get("blocked_by"), "blocked_by", number),
            "files": sorted(set(files)),
            "labels": [x for x in (entry.get("labels") or []) if isinstance(x, str)]
            if isinstance(entry.get("labels") or [], list)
            else [],
        }
    return issues


def pairs(value: object) -> list[list[int]]:
    if not isinstance(value, list):
        return []
    return [
        [n for n in group if isinstance(n, int) and not isinstance(n, bool)]
        for group in value
        if isinstance(group, list)
    ]


def exclude(
    issues: dict[int, dict],
    summary: dict,
    skip_labels: set[str],
    include: set[int],
    scoped: bool = False,
) -> dict[int, str]:
    """Return {issue: reason} for every issue the plan leaves out.

    With a scope, `issues` holds the listed issues only, and a cycle counts
    only when every member is listed.
    """
    excluded: dict[int, str] = {}
    for number, issue in issues.items():
        skipped = sorted(set(issue["labels"]) & skip_labels)
        if skipped:
            excluded[number] = (
                f"carries the label '{skipped[0]}', which auto-pilot skips; "
                "remove the label if no one is working on it"
            )
        elif issue["status"] in INCLUDABLE and number in include:
            continue
        elif issue["status"] not in RUNNABLE:
            reason = STATUS_REASON.get(issue["status"])
            excluded[number] = (
                reason.format(n=number)
                if reason
                else f"triage status '{issue['status']}' is not runnable"
            )
    for cycle in pairs(summary.get("circular_deps")):
        if scoped and any(number not in issues for number in cycle):
            continue
        for number in cycle:
            if number in issues:
                excluded.setdefault(number, "circular dependency; break the cycle first")
    changed = True
    while changed:
        changed = False
        for number, issue in issues.items():
            if number in excluded:
                continue
            for blocker in issue["blocked_by"]:
                if blocker in excluded:
                    excluded[number] = f"blocked by #{blocker}, which is excluded"
                    changed = True
                    break
    return excluded


def levels(
    issues: dict[int, dict], planned: set[int], order: dict[int, int]
) -> tuple[list[list[int]], set[int]]:
    """Kahn levels over in-plan blockers. Returns (levels, leftover cycle members)."""
    remaining = set(planned)
    done: set[int] = set()
    out: list[list[int]] = []
    while remaining:
        ready = [
            n
            for n in remaining
            if all(b in done or b not in planned for b in issues[n]["blocked_by"])
        ]
        if not ready:
            return out, remaining
        ready.sort(key=lambda n: (order.get(n, len(order)), n))
        out.append(ready)
        done.update(ready)
        remaining.difference_update(ready)
    return out, set()


def sessions(
    members: list[int],
    issues: dict[int, dict],
    co_dependent: list[list[int]],
    order: dict[int, int],
    max_sessions: int,
) -> list[list[int]]:
    """Group issues that must not run in parallel, then pack to max_sessions."""
    parent = {n: n for n in members}

    def find(n: int) -> int:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    owner: dict[str, int] = {}
    for number in members:
        for path in issues[number]["files"]:
            if path in owner:
                union(owner[path], number)
            else:
                owner[path] = number
    in_wave = set(members)
    for group in co_dependent:
        present = [n for n in group if n in in_wave]
        for other in present[1:]:
            union(present[0], other)

    def position(n: int) -> tuple[int, int]:
        return (order.get(n, len(order)), n)

    groups: dict[int, list[int]] = {}
    for number in members:
        groups.setdefault(find(number), []).append(number)
    components = [sorted(group, key=position) for group in groups.values()]
    components.sort(key=lambda group: position(group[0]))
    if len(components) > max_sessions:
        bins: list[list[int]] = [[] for _ in range(max_sessions)]
        for group in sorted(components, key=lambda g: (-len(g), position(g[0]))):
            target = min(range(max_sessions), key=lambda i: (len(bins[i]), i))
            bins[target].extend(group)
        components = [sorted(b, key=position) for b in bins if b]
        components.sort(key=lambda group: position(group[0]))
    return components


def build(
    payload: dict,
    max_sessions: int,
    skip_labels: set[str],
    include: set[int],
    scope: set[int] | None = None,
) -> dict:
    issues = parse_issues(payload)
    unknown = sorted(include - set(issues))
    if unknown:
        raise InputError(
            "--include names issue(s) the triage payload does not hold: "
            + ", ".join(f"#{n}" for n in unknown)
            + ". Pass only open issues that triage analyzed."
        )
    missing: list[int] = []
    left_out = 0
    ahead: list[dict] = []
    if scope is not None:
        stray = sorted(include - scope)
        if stray:
            raise InputError(
                "--include names issue(s) that --issues does not list: "
                + ", ".join(f"#{n}" for n in stray)
                + ". Add each one to --issues, or drop it from --include."
            )
        missing = sorted(scope - set(issues))
        left_out = len(set(issues) - scope)
        listed: dict[int, dict] = {}
        for number in sorted(scope & set(issues)):
            issue = issues[number]
            # An open blocker outside the list is not worked in this run: do not wait for it.
            outside = [b for b in issue["blocked_by"] if b in issues and b not in scope]
            if outside:
                ahead.append({"issue": number, "after": outside})
                kept = [b for b in issue["blocked_by"] if b not in outside]
                issue = {**issue, "blocked_by": kept}
            listed[number] = issue
        issues = listed
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    suggested = summary.get("suggested_order")
    order = (
        {n: i for i, n in enumerate(suggested) if isinstance(n, int)}
        if isinstance(suggested, list)
        else {}
    )
    excluded = exclude(issues, summary, skip_labels, include, scoped=scope is not None)
    planned = set(issues) - set(excluded)
    wave_levels, leftover = levels(issues, planned, order)
    for number in leftover:
        excluded[number] = "circular dependency; break the cycle first"
    co_dependent = pairs(summary.get("co_dependent"))
    waves = []
    for index, members in enumerate(wave_levels, start=1):
        groups = sessions(members, issues, co_dependent, order, max_sessions)
        blockers = sorted({b for n in members for b in issues[n]["blocked_by"]})
        waves.append(
            {
                "wave": index,
                "sessions": [
                    {"session": f"w{index}-s{i}", "issues": group}
                    for i, group in enumerate(groups, start=1)
                ],
                "blockers": blockers,
            }
        )
    return {
        "issues": issues,
        "order": order,
        "co_dependent": co_dependent,
        "waves": waves,
        "excluded": [
            {
                "issue": n,
                "status": issues[n]["status"],
                "title": issues[n]["title"],
                "reason": excluded[n],
            }
            for n in sorted(excluded)
        ]
        + [
            {"issue": n, "status": NOT_FOUND, "title": "", "reason": NOT_FOUND_REASON}
            for n in missing
        ],
        "scope": None
        if scope is None
        else {
            "listed": sorted(scope),
            "left_out": left_out,
            "ahead": [item for item in ahead if item["issue"] not in excluded],
        },
    }


def plan_output(payload: dict, plan: dict, max_sessions: int) -> dict:
    planned = [n for wave in plan["waves"] for s in wave["sessions"] for n in s["issues"]]
    updated = payload.get("updated")
    return {
        "ok": True,
        "mode": "plan",
        "triage_updated": updated if isinstance(updated, str) else None,
        "max_sessions": max_sessions,
        "scope": plan["scope"],
        "waves": plan["waves"],
        "excluded": plan["excluded"],
        "titles": {str(n): plan["issues"][n]["title"] for n in planned},
        "totals": {
            "planned": len(planned),
            "excluded": len(plan["excluded"]),
            "waves": len(plan["waves"]),
            "sessions": sum(len(w["sessions"]) for w in plan["waves"]),
        },
        "graph": {
            "issues": {
                str(n): {
                    "title": plan["issues"][n]["title"],
                    "blocked_by": plan["issues"][n]["blocked_by"],
                    "files": plan["issues"][n]["files"],
                }
                for n in planned
            },
            "order": [n for n, _ in sorted(plan["order"].items(), key=lambda kv: kv[1])],
            "co_dependent": plan["co_dependent"],
        },
    }


def load_saved_plan(saved: dict) -> dict:
    """Rebuild the planner's structures from a plan saved by plan mode."""
    graph = saved.get("graph")
    waves = saved.get("waves")
    if not isinstance(graph, dict) or not isinstance(waves, list):
        raise InputError(
            "the saved plan has no 'graph' or 'waves'. Save it again: "
            "waves.py .idd/triage.json > plan.json"
        )
    try:
        issues = {
            int(n): {
                "number": int(n),
                "title": clean_title(entry.get("title")),
                "blocked_by": int_list(entry.get("blocked_by"), "blocked_by", int(n)),
                "files": [f for f in entry.get("files") or [] if isinstance(f, str)],
            }
            for n, entry in graph.get("issues", {}).items()
        }
        order = {n: i for i, n in enumerate(graph.get("order") or []) if isinstance(n, int)}
        for wave in waves:
            for session in wave["sessions"]:
                for number in session["issues"]:
                    if number not in issues:
                        raise InputError(f"the saved plan lists #{number} but its graph does not")
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise InputError(
            f"the saved plan is malformed ({exc}). Save it again: "
            "waves.py .idd/triage.json > plan.json"
        ) from None
    return {
        "issues": issues,
        "order": order,
        "co_dependent": pairs(graph.get("co_dependent")),
        "waves": waves,
    }


def parse_labels(values: list[str]) -> set[str]:
    """Each value is JSON (a string or a list of strings) or a comma-separated list."""
    labels: set[str] = set()
    for value in values:
        value = value.strip()
        if not value:
            continue
        try:
            parsed = json.loads(value)
        except ValueError:
            parsed = value.split(",")
        if isinstance(parsed, str):
            parsed = [parsed]
        if not isinstance(parsed, list):
            continue
        labels.update(x.strip() for x in parsed if isinstance(x, str) and x.strip())
    return labels


def wave_output(plan: dict, wave_number: int, closed: set[int], max_sessions: int) -> dict:
    match = [w for w in plan["waves"] if w["wave"] == wave_number]
    if not match:
        fail(
            2,
            f"--wave {wave_number} is outside the plan, which has {len(plan['waves'])} wave(s). "
            "Pass a wave number the plan lists.",
        )
    members = [n for s in match[0]["sessions"] for n in s["issues"]]
    issues = plan["issues"]
    runnable: list[int] = []
    held = []
    dropped = []
    for number in members:
        if number in closed:
            dropped.append({"issue": number, "reason": "already closed"})
            continue
        open_blockers = [b for b in issues[number]["blocked_by"] if b not in closed]
        if open_blockers:
            reason = "blocker " + ", ".join(f"#{b}" for b in open_blockers) + " still open"
            held.append({"issue": number, "reason": reason})
        else:
            runnable.append(number)
    groups = sessions(runnable, issues, plan["co_dependent"], plan["order"], max_sessions)
    return {
        "ok": True,
        "mode": "wave",
        "wave": wave_number,
        "sessions": [
            {"session": f"w{wave_number}-s{i}", "issues": group}
            for i, group in enumerate(groups, start=1)
        ],
        "held": held,
        "dropped": dropped,
        "titles": {str(n): issues[n]["title"] for n in runnable},
    }


def render(result: dict) -> str:
    lines: list[str] = []
    titles = result.get("titles", {})

    def session_lines(session: dict) -> None:
        lines.append(f"    {session['session']}")
        for number in session["issues"]:
            lines.append(f"      #{number}  {titles.get(str(number), '')}".rstrip())

    if result["mode"] == "plan":
        totals = result["totals"]
        lines.append(
            f"Plan: {totals['waves']} wave(s) · {totals['planned']} issue(s) · "
            f"{totals['excluded']} excluded · triage updated {result['triage_updated'] or 'unknown'}"
        )
        scope = result.get("scope")
        if isinstance(scope, dict) and isinstance(scope.get("listed"), list):
            lines.append(
                "  Scope: --issues "
                + ", ".join(f"#{n}" for n in scope["listed"])
                + f" · {scope.get('left_out', 0)} other open issue(s) left out"
            )
        for wave in result["waves"]:
            lines.append(f"  Wave {wave['wave']} ({len(wave['sessions'])} session(s) in parallel)")
            for session in wave["sessions"]:
                session_lines(session)
        ahead = scope.get("ahead") if isinstance(scope, dict) else None
        if isinstance(ahead, list) and ahead:
            lines.append("  Not waited for (open, not in --issues)")
            for item in ahead:
                lines.append(
                    f"    #{item['issue']}  runs without "
                    + ", ".join(f"#{b}" for b in item["after"])
                    + ", which triage orders first"
                )
        if result["excluded"]:
            lines.append("  Excluded")
            for item in result["excluded"]:
                lines.append(f"    #{item['issue']}  {item['reason']}")
    else:
        lines.append(f"Wave {result['wave']}: {len(result['sessions'])} session(s) in parallel")
        for session in result["sessions"]:
            session_lines(session)
        for label in ("held", "dropped"):
            for item in result[label]:
                lines.append(f"  {label}: #{item['issue']}  {item['reason']}")
    return "\n".join(lines)


def parse_numbers(value: str, flag: str) -> set[int]:
    numbers: set[int] = set()
    for part in value.replace("#", "").replace(",", " ").split():
        if not (part.isascii() and part.isdigit()):
            fail(
                2,
                f"{flag} takes comma-separated issue numbers; got '{part}'. Example: {flag} 12,15",
            )
        numbers.add(int(part))
    return numbers


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Plan dependency waves and parallel sessions from .idd/triage.json, "
        "or gate one wave of a saved plan.",
        epilog="Examples: waves.py .idd/triage.json > plan.json | "
        "waves.py .idd/triage.json --issues 12,15,20 > plan.json | "
        "waves.py plan.json --text | waves.py plan.json --wave 2 --closed 12,15",
    )
    parser.add_argument(
        "source",
        help="plan mode: the issue-triage payload (.idd/triage.json); "
        "wave mode: a plan saved from plan mode",
    )
    parser.add_argument(
        "--max-sessions",
        type=int,
        default=None,
        help="parallel sessions per wave (1-8; default 3, or the saved plan's value)",
    )
    parser.add_argument(
        "--skip-labels",
        action="append",
        default=[],
        metavar="LABELS",
        help="plan mode, repeatable: labels that exclude an issue; a JSON string, "
        "a JSON list, or a comma-separated list",
    )
    parser.add_argument(
        "--include",
        default="",
        metavar="ISSUES",
        help="plan mode: plan these issues even when triage marks them unclear or maybe-fixed",
    )
    parser.add_argument(
        "--issues",
        default=None,
        metavar="ISSUES",
        help="plan mode: plan only these issues (the scope), or 'all' for every open issue; "
        "an open blocker outside the list is not waited for and the plan names it",
    )
    parser.add_argument("--wave", type=int, help="print only this wave, gated by --closed")
    parser.add_argument(
        "--closed",
        default=None,
        help="comma-separated numbers of issues that are closed now (with --wave)",
    )
    parser.add_argument("--text", action="store_true", help="print the readable plan, not JSON")
    args = parser.parse_args()

    if args.max_sessions is not None and not 1 <= args.max_sessions <= MAX_SESSIONS_LIMIT:
        fail(
            2,
            f"--max-sessions must be between 1 and {MAX_SESSIONS_LIMIT}; got {args.max_sessions}.",
        )
    if args.closed is not None and args.wave is None:
        fail(2, "--closed only applies with --wave K. Add --wave, or drop --closed.")
    if args.wave is not None and args.closed is None:
        fail(
            2,
            "--wave K needs --closed with the issue numbers that are closed now "
            "(use --closed '' for none).",
        )
    if args.wave is not None and (args.skip_labels or args.include or args.issues is not None):
        fail(
            2,
            "--skip-labels, --include and --issues apply in plan mode only; "
            "the saved plan already used them.",
        )
    scope = None
    if args.issues is not None and args.issues.strip().lower() != "all":
        scope = parse_numbers(args.issues, "--issues")
        if not scope:
            fail(
                2,
                "--issues needs at least one issue number. Example: --issues 12,15. "
                "Pass --issues all to plan every open issue.",
            )

    try:
        payload = load(args.source)
        saved = payload.get("mode") == "plan"
        if args.wave is None and saved:
            if (
                not args.text
                or args.skip_labels
                or args.include
                or args.max_sessions
                or args.issues is not None
            ):
                fail(
                    2,
                    f"{args.source} is a saved plan: print it with --text alone, or gate a "
                    "wave with --wave K --closed LIST. Plan mode reads .idd/triage.json.",
                )
            load_saved_plan(payload)
            result = payload
        elif args.wave is None:
            max_sessions = args.max_sessions or 3
            plan = build(
                payload,
                max_sessions,
                parse_labels(args.skip_labels),
                parse_numbers(args.include, "--include"),
                scope,
            )
            result = plan_output(payload, plan, max_sessions)
        else:
            if not saved:
                fail(
                    2,
                    f"{args.source} is not a saved plan. Save one first "
                    "(waves.py .idd/triage.json > plan.json) and pass that file with --wave.",
                )
            plan = load_saved_plan(payload)
            saved_max = payload.get("max_sessions")
            max_sessions = args.max_sessions or (saved_max if isinstance(saved_max, int) else 3)
            result = wave_output(
                plan, args.wave, parse_numbers(args.closed, "--closed"), max_sessions
            )
    except InputError as exc:
        fail(3, str(exc))

    print(render(result) if args.text else json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
