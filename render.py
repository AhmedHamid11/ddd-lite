#!/usr/bin/env python3
"""ddd render: lint a reply record, then print it as readable Markdown ending in its `ddd-record:` line.
Usage: render.py <record.json>"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint

FOOTER_PREFIX = "ddd-record: "


def load_record(path):
    with open(path) as record_file:
        text = "\n".join(line for line in record_file.read().splitlines() if not line.strip().startswith("```"))
    return json.loads(text)


def label(key):
    return key.replace("_", " ").capitalize()


def cell(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(cell(item) for item in value) if value else "none"
    if isinstance(value, dict):
        return "; ".join(f"{label(key)}: {cell(item)}" for key, item in value.items())
    return str(value).replace("|", "\\|").replace("\n", " ")


def is_scalar(value):
    return not isinstance(value, (list, dict))


def table(rows):
    columns = list(rows[0].keys())
    lines = ["| " + " | ".join(label(column) for column in columns) + " |",
             "|" + "---|" * len(columns)]
    for row in rows:
        lines.append("| " + " | ".join(cell(row.get(column, "")) for column in columns) + " |")
    return lines


def render_field(key, value):
    if is_scalar(value):
        return [f"**{label(key)}:** {cell(value)}"]
    if not value:
        return [f"**{label(key)}:** none"]
    if isinstance(value, dict):
        return [f"**{label(key)}**"] + [f"- {label(inner)}: {cell(item)}" for inner, item in value.items()]
    if all(isinstance(item, dict) and all(is_scalar(part) for part in item.values()) for item in value):
        return [f"**{label(key)}**", ""] + table(value)
    return [f"**{label(key)}**"] + [f"- {cell(item)}" for item in value]


def render(reply):
    lines = [f"### ddd {reply.get('mode', '?')}: {reply.get('status', '?')}", ""]
    for key, value in reply.items():
        if key in ("mode", "status"):
            continue
        lines += render_field(key, value)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def footer(path):
    return FOOTER_PREFIX + os.path.abspath(path)


def main():
    if len(sys.argv) != 2:
        print(__doc__.strip())
        sys.exit(2)
    try:
        reply = load_record(sys.argv[1])
    except (OSError, ValueError) as error:
        print(f"cannot read the record: {error}")
        sys.exit(1)
    if isinstance(reply, dict) and reply.get("status") != "questioning":
        errors = lint.reply_errors(json.dumps(reply), no_paths=False)
        if errors:
            print("\n".join(errors))
            sys.exit(1)
    print(render(reply))
    print(footer(sys.argv[1]))


if __name__ == "__main__":
    main()
