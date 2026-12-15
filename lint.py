#!/usr/bin/env python3
"""ddd linter. Subcommands: reply <file> [--no-paths] | spec <file> | reflib <file> | diff <file>."""
import json
import os
import re
import sys

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_RECORD_CHARS = 4000


def schema():
    raw = open(os.path.join(SKILL_DIR, "PROTOCOL.md")).read()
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
        if not isinstance(value, str) or not value.endswith(".html"):
            return [f"{loc}: expected page, an x .html file"]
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


def main_reply(file, no_paths):
    modes = schema()
    raw = open(file).read()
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
            errors = [f"top-level keys {','.join(base)} != required {','.join(want)}"]
        elif not any(l.strip().startswith("```json") for l in raw.splitlines()):
            errors = ["reply must be emitted inside a ```json code fence"]
        else:
            errors = []
            for k, t in variant.items():
                errors += check(reply[k], t, k, no_paths)
            if len(json.dumps(reply, separators=(",", ":"))) > MAX_RECORD_CHARS:
                errors.append(f"record >{MAX_RECORD_CHARS} chars: too verbose")
    except ValueError as e:
        errors = [str(e)]
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def reflib_errors(file):
    lines = open(file).read().splitlines()
    body_start = next((i for i, l in enumerate(lines) if re.match(r"^## ", l)),
                      len(lines))
    head = lines[:body_start]
    entries = lines[body_start:]
    index_lines = [l for l in head[1:] if l.strip()]
    index_ids = [l.split(" | ")[0][2:] for l in index_lines if re.match(r"^- ", l)]
    errors = []
    if (lines[0] if lines else "") != "# Reference library — index":
        errors.append("line 1 must be '# Reference library — index'")
    if len(index_lines) > 50:
        errors.append(f"index has {len(index_lines)} lines, max 50")
    for l in index_lines:
        if not re.match(r"^- [a-z0-9-]+ \| \d{4}-\d{2}-\d{2} \| .+$", l):
            errors.append(f"bad index line: {l[:71]}")
    sections = [{"line": i + body_start + 1, "head": l}
                for i, l in enumerate(entries) if re.match(r"^## ", l)]
    for s in sections:
        if not re.match(r"^## [a-z0-9-]+ — \d{4}-\d{2}-\d{2}$", s["head"]):
            errors.append(f"line {s['line']}: bad entry header: {s['head']}")
        else:
            sid = re.match(r"^## ([a-z0-9-]+) — ", s["head"]).group(1)
            if sid not in index_ids:
                errors.append(f"line {s['line']}: entry has no index line: {s['head']}")
    bounds = [s["line"] for s in sections] + [len(lines) + 1]
    for i, s in enumerate(sections):
        nxt = bounds[i + 1]
        body = sum(1 for l in lines[s["line"]:nxt - 1] if l.strip())
        if body > 8:
            errors.append(f"line {s['line']}: entry body {body} lines, max 8")
    return errors


def spec_errors(file):
    sections = {}
    current = None
    for line in open(file).read().splitlines():
        heading = re.match(r"^## (.+?)\s*$", line)
        if heading:
            current = heading.group(1).lower()
            sections[current] = []
        elif current is not None and line.strip():
            sections[current].append(line.strip())
    errors = []
    if not sections.get("outcome"):
        errors.append("missing '## Outcome' with at least one line: say what the user gets")
    if not any(line.startswith("- ") for line in sections.get("done looks like", [])):
        errors.append("missing '## Done looks like' with at least one '- ' line: say how to tell it is done")
    if not sections.get("ripples"):
        errors.append("missing '## Ripples': list what else this touches, or write 'None'")
    for line in sections.get("ripples", []):
        if line.lower() != "none" and not re.match(r"^- (high|low) \| .+ \| .+$", line):
            errors.append(f"bad ripple line, want '- high|low | what it touches | fix': {line[:71]}")
    return errors


def main_spec(file):
    errors = spec_errors(file)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def main_reflib(file):
    errors = reflib_errors(file)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def main_diff(file):
    added = [l[1:] for l in open(file).read().splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    errors = []
    for i, l in enumerate(added):
        if re.match(r"^\s*(//|#|/\*|<!--)", l):
            errors.append(f"added comment line {i + 1}: {l.strip()[:61]}")
    for l in added:
        if re.search(r"\b\w+__c\b", l) and not re.search(
                r"\b(CUST|CMET|COMM|TSS|OS)__\w+__c\b", l):
            errors.append(f"custom field without domain prefix: {l.strip()[:81]}")
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("ok")


def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "reply":
        main_reply(args[1], "--no-paths" in args[2:])
    elif len(args) == 2 and args[0] == "reflib":
        main_reflib(args[1])
    elif len(args) == 2 and args[0] == "diff":
        main_diff(args[1])
    elif len(args) == 2 and args[0] == "spec":
        main_spec(args[1])
    else:
        print("usage: lint.py reply <file> [--no-paths] | spec <file> | reflib <file> | diff <file>")
        sys.exit(2)


if __name__ == "__main__":
    main()
