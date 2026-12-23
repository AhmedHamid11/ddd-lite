#!/usr/bin/env python3
"""ddd linter. Subcommands: reply <file> [--no-paths] | spec <file> | diff <file>."""
import json
import os
import re
import sys

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_RECORD_CHARS = 4000

sys.path.insert(0, SKILL_DIR)
import flight
import loop


def schema():
    with open(os.path.join(SKILL_DIR, "PROTOCOL.md")) as protocol_file:
        raw = protocol_file.read()
    lines = raw.splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "```json")
    body = []
    for l in lines[start + 1:]:
        if l.strip() == "```":
            break
        body.append(l)
    return json.loads("\n".join(body))["modes"]


def page_shows_it_working(page_spec_path):
    try:
        with open(page_spec_path) as page_spec_file:
            page_spec = json.load(page_spec_file)
    except (OSError, ValueError):
        return False
    if not isinstance(page_spec, dict):
        return False
    posts = [post for post in page_spec.get("thread") or [] if isinstance(post, dict)]
    return bool(page_spec.get("media")) or any("image" in post or "code" in post for post in posts)


def type_name(t):
    if isinstance(t, str):
        return t
    if isinstance(t, list):
        return "enum" if t and t[0] == "enum" else "list"
    return "record"


def check(value, t, loc, no_paths):
    kind = type_name(t)
    if kind == "line":
        if not isinstance(value, str):
            return [f"{loc}: expected line, got {type(value).__name__}"]
        if "\n" in value or len(value) > 160:
            return [f"{loc}: line must be one line, <=160 chars"]
        return []
    if kind == "path":
        if not isinstance(value, str):
            return [f"{loc}: expected path"]
        if not no_paths and not os.path.exists(value):
            return [f"{loc}: path does not exist: {value}"]
        return []
    if kind == "page":
        if isinstance(value, str) and value.startswith("none: ") and value[6:].strip():
            return []
        if not isinstance(value, str) or not value.endswith(".html"):
            return [f"{loc}: expected page, an x .html file or 'none: <why>'"]
        if no_paths:
            return []
        if not os.path.exists(value):
            return [f"{loc}: page does not exist: {value}"]
        page_spec_path = os.path.join(os.path.dirname(os.path.abspath(value)), "x-spec.json")
        if not os.path.exists(page_spec_path):
            return [f"{loc}: no x-spec.json beside the page; build it with the x steps"]
        if not page_shows_it_working(page_spec_path):
            return [f"{loc}: page has no picture and no real output; show it working end to end"]
        return []
    if kind == "url":
        if isinstance(value, str) and re.match(r"^https?://", value):
            return []
        return [f"{loc}: expected url"]
    if kind == "bool":
        if isinstance(value, bool):
            return []
        return [f"{loc}: expected bool"]
    if kind == "enum":
        if value in t[1:]:
            return []
        return [f"{loc}: {value} not in {','.join(str(v) for v in t[1:])}"]
    if kind == "record":
        if not isinstance(value, dict):
            return [f"{loc}: expected record"]
        want = sorted(t.keys())
        got = sorted(value.keys())
        errors = []
        if want != got:
            errors.append(f"{loc}: keys {','.join(got)} != required {','.join(want)}")
        for k, vt in t.items():
            if k in value:
                errors += check(value[k], vt, f"{loc}.{k}", no_paths)
        return errors
    if kind == "list":
        if not isinstance(value, list):
            return [f"{loc}: expected list"]
        errors = []
        for i, item in enumerate(value):
            errors += check(item, t[0], f"{loc}[{i}]", no_paths)
        return errors
    return [f"{loc}: unknown type {t}"]


PHILOSOPHIZE_PASS_ORDER = ["question", "delete", "simplify", "speed-up", "automate"]


PHILOSOPHIZE_REPORT_RE = re.compile(r"^Status: reported$", re.MULTILINE)
PHILOSOPHIZE_CHANGE_RE = re.compile(r"impact:\s*(high|low)\s+pass:\s*(\S+)")


def is_philosophize_report(raw):
    return bool(PHILOSOPHIZE_REPORT_RE.search(raw))


def philosophize_report_errors(raw):
    errors = []
    lines = raw.splitlines()
    stripped = [l.strip() for l in lines]
    if not any(l.startswith("```") for l in stripped):
        errors.append("report: put the whole report in one code block")
    if "Verdict:" not in " ".join(stripped):
        errors.append("verdict: missing Verdict line")
    if not any(l.startswith("Approve:") for l in stripped):
        errors.append("approve: missing Approve line")
    passes = []
    if "Passes" not in stripped:
        errors.append("passes: missing Passes block")
    else:
        for l in stripped[stripped.index("Passes") + 1:]:
            if not l:
                break
            passes.append(l.split()[0])
    if passes != PHILOSOPHIZE_PASS_ORDER:
        errors.append("passes: run all five in order — " + ", ".join(PHILOSOPHIZE_PASS_ORDER))
    changes = []
    if "Changes" not in stripped:
        errors.append("changes: missing Changes block")
    else:
        for l in stripped[stripped.index("Changes") + 1:]:
            if l.startswith(("Tradeoff grid", "Approve:", "```")):
                break
            match = PHILOSOPHIZE_CHANGE_RE.search(l)
            if match:
                changes.append((match.group(2), match.group(1)))
    order = {name: i for i, name in enumerate(PHILOSOPHIZE_PASS_ORDER)}
    sequence = [order.get(name, -1) for name, _ in changes]
    if sequence != sorted(sequence):
        errors.append("changes: list them in pass order")
    within_pass = {}
    for name, impact in changes:
        within_pass.setdefault(name, []).append(impact)
    for impacts in within_pass.values():
        if impacts != sorted(impacts, key=lambda i: i != "high"):
            errors.append("changes: high impact first within a pass")
            break
    return errors


def reply_errors(raw, no_paths=False):
    if is_philosophize_report(raw):
        return philosophize_report_errors(raw)
    modes = schema()
    try:
        reply = json.loads("\n".join(
            l for l in raw.splitlines() if not l.strip().startswith("```")))
        base = sorted(reply.keys())
        if "mode" not in base:
            raise ValueError("missing mode")
        if "status" not in base:
            raise ValueError("missing status")
        mode = reply["mode"]
        if mode not in modes:
            raise ValueError(f"unknown mode {mode}")
        variants = modes[mode]
        if reply["status"] not in variants:
            raise ValueError(f"status {reply['status']} not a {mode} variant")
        variant = variants[reply["status"]]
        want = sorted(list(variant.keys()) + ["status", "mode"])
        if want != base:
            return [f"top-level keys {','.join(base)} != required {','.join(want)}"]
        errors = []
        for k, t in variant.items():
            errors += check(reply[k], t, k, no_paths)
        if len(json.dumps(reply, separators=(",", ":"))) > MAX_RECORD_CHARS:
            errors.append(f"record >{MAX_RECORD_CHARS} chars: too verbose")
        if not errors and not no_paths and (mode, reply["status"]) == ("loop", "ready"):
            errors += loop.ready_errors(reply)
        if not errors and not no_paths and (mode, reply["status"]) == ("flight-controller", "board"):
            errors += flight.board_errors(reply)
        return errors
    except ValueError as e:
        return [str(e)]


def main_reply(file, no_paths):
    with open(file) as reply_file:
        raw = reply_file.read()
    errors = reply_errors(raw, no_paths=no_paths)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def main_spec(file):
    errors = loop.spec_errors(file)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def repo_config(start_dir=None):
    current = os.path.abspath(start_dir or os.getcwd())
    while True:
        candidate = os.path.join(current, ".ddd-config.json")
        if os.path.isfile(candidate):
            try:
                with open(candidate) as config_file:
                    data = json.load(config_file)
                return data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                return {}
        parent = os.path.dirname(current)
        if parent == current:
            return {}
        current = parent


def main_diff(file):
    with open(file) as diff_file:
        diff_lines = diff_file.read().splitlines()
    added = [l[1:] for l in diff_lines
             if l.startswith("+") and not l.startswith("+++")]
    errors = []
    for i, l in enumerate(added):
        if re.match(r"^\s*(//|#|/\*|<!--)", l):
            errors.append(f"added comment line {i + 1}: {l.strip()[:61]}")
    prefixes = repo_config().get("custom_field_prefixes") or []
    if prefixes:
        pattern = r"\b(" + "|".join(re.escape(p) for p in prefixes) + r")__\w+__c\b"
        for l in added:
            if re.search(r"\b\w+__c\b", l) and not re.search(pattern, l):
                errors.append(f"custom field without domain prefix: {l.strip()[:81]}")
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "reply":
        main_reply(args[1], "--no-paths" in args[2:])
    elif len(args) == 2 and args[0] == "diff":
        main_diff(args[1])
    elif len(args) == 2 and args[0] == "spec":
        main_spec(args[1])
    else:
        print("usage: lint.py reply <file> [--no-paths] | spec <file> | diff <file>")
        sys.exit(2)


if __name__ == "__main__":
    main()
