#!/usr/bin/env python3
"""tracking-plan-diff: compare an analytics tracking plan with the tracking calls in your code.

Finds events that ship without a plan (unplanned), planned events no code sends
(unimplemented), near-duplicate names, names that break your convention, and
properties sent that the plan does not list. Standard library only, read-only,
no network.

Usage:
  python tracking_plan_diff.py PLAN CODE_DIR [--convention snake|title|camel|any]
                               [--json] [--fail-on unplanned,unimplemented,...]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys

__version__ = "0.1.0"

CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".py", ".rb",
            ".swift", ".kt", ".java", ".dart", ".go", ".php"}
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", "vendor", "Pods", ".venv",
             "venv", "__pycache__", "coverage", ".turbo"}
CHECKS = ("unplanned", "unimplemented", "near_duplicate", "naming", "unplanned_property")

# Calls whose first argument is the event name. The receiver is optional, so
# both `analytics.track("x")` and a bare `track("x")` match.
CALL_RE = re.compile(
    r"""(?:\b[\w$]+\s*\.\s*)?                       # optional receiver
        \b(track|trackEvent|logEvent|capture|sendEvent|recordEvent)\s*\(\s*
        (?P<q>["'`])(?P<name>[^"'`\n]{1,120})(?P=q)  # literal event name
    """, re.X)
# gtag('event', 'name', {...})
GTAG_RE = re.compile(r"""\bgtag\s*\(\s*["']event["']\s*,\s*(?P<q>["'])(?P<name>[^"'\n]{1,120})(?P=q)""")
# Calls with a non-literal first argument, which we cannot resolve statically.
DYNAMIC_RE = re.compile(
    r"""(?:\b[\w$]+\s*\.\s*)?\b(track|trackEvent|logEvent|capture|sendEvent|recordEvent)\s*\(\s*(?![\s"'`)])""")
KEY_RE = re.compile(r"""(?:^\s*|[{,]\s*)(?:["'](?P<q>[\w.\- ]+)["']|(?P<b>[A-Za-z_$][\w$]*))\s*:""")


# ---------------- plan ----------------

def load_plan(path: str) -> dict[str, set[str]]:
    """Return {event_name: set(property names)}.

    Accepts JSON (a list of {"event"|"name", "properties"} or {"events": [...]},
    or an object mapping event -> [properties]) and CSV with an event column
    and an optional properties column (separated by ; or |) or one row per property.
    """
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    plan: dict[str, set[str]] = {}
    if path.lower().endswith(".json"):
        data = json.loads(text)
        if isinstance(data, dict) and "events" in data:
            data = data["events"]
        if isinstance(data, dict):
            for name, props in data.items():
                plan[str(name)] = set(_props(props))
        else:
            for item in data:
                if isinstance(item, str):
                    plan.setdefault(item, set())
                    continue
                name = item.get("event") or item.get("name")
                if not name:
                    raise ValueError(f"plan entry without an event name: {item!r}")
                plan.setdefault(str(name), set()).update(_props(item.get("properties", [])))
        return plan
    rows = list(csv.DictReader(text.splitlines()))
    if not rows:
        return plan
    cols = {c.lower().strip(): c for c in rows[0].keys() if c}
    ecol = next((cols[c] for c in ("event", "event name", "event_name", "name") if c in cols), None)
    if not ecol:
        raise ValueError("CSV plan needs an 'event' column")
    pcol = next((cols[c] for c in ("properties", "property", "property name", "property_name", "props") if c in cols), None)
    for r in rows:
        name = (r.get(ecol) or "").strip()
        if not name:
            continue
        plan.setdefault(name, set())
        if pcol and r.get(pcol):
            plan[name].update(p.strip() for p in re.split(r"[;|]", r[pcol]) if p.strip())
    return plan


def _props(props) -> list[str]:
    if isinstance(props, dict):
        return [str(k) for k in props]
    if isinstance(props, list):
        return [str(p["name"] if isinstance(p, dict) else p) for p in props]
    return []


# ---------------- code ----------------

def _object_after(text: str, start: int) -> str:
    """Return the first {...} literal after start (same call), or ''."""
    i, depth, n = start, 0, len(text)
    # find the comma after the name, then an opening brace before the call closes
    paren = 0
    while i < n:
        c = text[i]
        if c == "(":
            paren += 1
        elif c == ")":
            if paren == 0:
                return ""
            paren -= 1
        elif c == "{":
            break
        elif c == ";" and paren == 0:
            return ""
        i += 1
    if i >= n:
        return ""
    j = i
    while j < n:
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1
    return ""


def _top_keys(obj: str) -> set[str]:
    """Keys at the top level of an object/dict literal."""
    body, depth, flat = obj[1:-1], 0, []
    for c in body:
        if c in "{[(":
            depth += 1
        elif c in "}])":
            depth -= 1
        flat.append(c if depth == 0 else " ")
    keys = set()
    for part in "".join(flat).split(","):
        part = part.strip()
        if not part or part.startswith("..") or part.startswith("**"):
            continue  # spread: keys unknown statically
        m = KEY_RE.match(part)
        if m:
            keys.add(m.group("q") or m.group("b"))
        elif re.fullmatch(r"[A-Za-z_$][\w$]*", part):
            keys.add(part)  # JS shorthand property: { source }
    return keys


def scan(root: str) -> tuple[list[dict], list[dict]]:
    """Return (calls, dynamic_calls). Each call: {event, file, line, properties}."""
    calls, dynamic = [], []
    paths = [root] if os.path.isfile(root) else []
    if not paths:
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            paths += [os.path.join(d, f) for f in sorted(files) if os.path.splitext(f)[1].lower() in CODE_EXT]
    base = os.path.dirname(root) if os.path.isfile(root) else root
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        rel = os.path.relpath(p, base)
        seen = set()
        for rx in (CALL_RE, GTAG_RE):
            for m in rx.finditer(text):
                name = m.group("name").strip()
                if "${" in name or "{" in name:
                    dynamic.append({"file": rel, "line": text.count("\n", 0, m.start()) + 1, "snippet": name})
                    continue
                seen.add(m.start("name"))
                obj = _object_after(text, m.end())
                calls.append({"event": name, "file": rel, "line": text.count("\n", 0, m.start()) + 1,
                              "properties": sorted(_top_keys(obj)) if obj else []})
        for m in DYNAMIC_RE.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            before = text[max(0, m.start() - 12):m.start()]
            if re.search(r"\b(def|function|fun|func|void|async)\s+$", before):
                continue  # a definition, not a call
            end = text.find("\n", m.start())
            snippet = text[m.start():end if end != -1 else len(text)].strip()[:80]
            dynamic.append({"file": rel, "line": line, "snippet": snippet})
    return calls, dynamic


# ---------------- checks ----------------

def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def lev(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


CONVENTIONS = {
    "snake": re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$"),
    "title": re.compile(r"^[A-Z][a-z0-9]*( [A-Z][a-z0-9]*)+$"),
    "camel": re.compile(r"^[a-z][a-z0-9]*([A-Z][a-z0-9]*)+$"),
}


def compare(plan: dict, calls: list[dict], dynamic: list[dict], convention: str = "any") -> dict:
    code_events: dict[str, list[dict]] = {}
    for c in calls:
        code_events.setdefault(c["event"], []).append(c)
    planned = set(plan)
    shipped = set(code_events)
    by_norm = {}
    for n in planned | shipped:
        by_norm.setdefault(norm(n), set()).add(n)

    unplanned = []
    for ev in sorted(shipped - planned):
        hint = sorted(by_norm.get(norm(ev), set()) & planned)
        if not hint:
            hint = sorted(p for p in planned if lev(norm(ev), norm(p)) <= 2)
        unplanned.append({"event": ev, "locations": [f"{c['file']}:{c['line']}" for c in code_events[ev]],
                          "did_you_mean": hint})
    unimplemented = [{"event": ev} for ev in sorted(planned - shipped)]

    near = []
    names = sorted(planned | shipped)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if norm(a) == norm(b) or (len(norm(a)) > 5 and lev(norm(a), norm(b)) <= 1):
                near.append({"names": [a, b], "in_plan": [n for n in (a, b) if n in planned],
                             "in_code": [n for n in (a, b) if n in shipped]})

    naming = []
    if convention in CONVENTIONS:
        rx = CONVENTIONS[convention]
        for ev in names:
            if not rx.match(ev):
                naming.append({"event": ev, "where": "plan" if ev in planned and ev not in shipped else "code" if ev not in planned else "plan and code",
                               "expected": convention})

    props = []
    for ev in sorted(shipped & planned):
        allowed = plan[ev]
        if not allowed:
            continue
        for c in code_events[ev]:
            extra = sorted(set(c["properties"]) - allowed)
            if extra:
                props.append({"event": ev, "location": f"{c['file']}:{c['line']}", "unplanned_properties": extra})

    return {
        "version": __version__,
        "summary": {"planned_events": len(planned), "events_in_code": len(shipped), "tracking_calls": len(calls),
                    "matched": len(planned & shipped), "unplanned": len(unplanned), "unimplemented": len(unimplemented),
                    "near_duplicate": len(near), "naming": len(naming), "unplanned_property": len(props),
                    "dynamic_calls_not_checked": len(dynamic),
                    "coverage_pct": round(100 * len(planned & shipped) / len(planned), 1) if planned else None},
        "unplanned": unplanned, "unimplemented": unimplemented, "near_duplicate": near,
        "naming": naming, "unplanned_property": props, "dynamic_calls": dynamic,
    }


def to_markdown(r: dict) -> str:
    s = r["summary"]
    cov = "n/a" if s["coverage_pct"] is None else f"{s['coverage_pct']}%"
    out = ["# Tracking Plan Diff", "",
           f"**{s['matched']} of {s['planned_events']}** planned events are sent by the code ({cov}). "
           f"{s['tracking_calls']} tracking calls scanned.", "",
           "| Check | Count |", "|---|---|",
           f"| Unplanned events (in code, not in plan) | {s['unplanned']} |",
           f"| Unimplemented events (in plan, no code sends them) | {s['unimplemented']} |",
           f"| Near-duplicate names | {s['near_duplicate']} |",
           f"| Naming convention breaks | {s['naming']} |",
           f"| Unplanned properties | {s['unplanned_property']} |",
           f"| Dynamic calls not checked | {s['dynamic_calls_not_checked']} |", ""]
    if r["unplanned"]:
        out += ["## Unplanned events", ""]
        for u in r["unplanned"]:
            hint = f" (did you mean `{'`, `'.join(u['did_you_mean'])}`?)" if u["did_you_mean"] else ""
            out.append(f"- `{u['event']}` at {', '.join(u['locations'])}{hint}")
        out.append("")
    if r["unimplemented"]:
        out += ["## Unimplemented events", ""] + [f"- `{u['event']}`" for u in r["unimplemented"]] + [""]
    if r["near_duplicate"]:
        out += ["## Near-duplicate names", ""] + [f"- `{n['names'][0]}` vs `{n['names'][1]}`" for n in r["near_duplicate"]] + [""]
    if r["naming"]:
        out += ["## Naming convention breaks", ""] + [f"- `{n['event']}` ({n['where']}), expected {n['expected']}" for n in r["naming"]] + [""]
    if r["unplanned_property"]:
        out += ["## Unplanned properties", ""] + [f"- `{p['event']}` at {p['location']}: {', '.join('`' + x + '`' for x in p['unplanned_properties'])}" for p in r["unplanned_property"]] + [""]
    if r["dynamic_calls"]:
        out += ["## Dynamic calls (event name not a literal, not checked)", ""] + [f"- {d['file']}:{d['line']} `{d['snippet']}`" for d in r["dynamic_calls"]] + [""]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tracking-plan-diff", description="Compare a tracking plan with the tracking calls in your code.")
    ap.add_argument("plan", help="tracking plan: .json or .csv")
    ap.add_argument("code", help="code folder or file to scan")
    ap.add_argument("--convention", choices=["any", "snake", "title", "camel"], default="any", help="event naming convention to enforce")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--fail-on", default="", help="comma list of checks that fail the run: " + ",".join(CHECKS))
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)
    for p in (a.plan, a.code):
        if not os.path.exists(p):
            print(f"error: not found: {p}", file=sys.stderr)
            return 2
    fail = [x.strip() for x in a.fail_on.split(",") if x.strip()]
    bad = [x for x in fail if x not in CHECKS]
    if bad:
        print(f"error: unknown check(s) in --fail-on: {', '.join(bad)}", file=sys.stderr)
        return 2
    try:
        plan = load_plan(a.plan)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: could not read plan: {e}", file=sys.stderr)
        return 2
    calls, dynamic = scan(a.code)
    r = compare(plan, calls, dynamic, a.convention)
    print(json.dumps(r, indent=2) if a.json else to_markdown(r))
    return 1 if any(r["summary"][c] for c in fail) else 0


if __name__ == "__main__":
    sys.exit(main())
