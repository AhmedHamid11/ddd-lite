#!/usr/bin/env python3
"""ddd render: lint a reply record, then print it as readable Markdown ending in its `ddd-record:` line.
Usage: render.py <record.json>"""
import json
import os
import re
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint

FOOTER_PREFIX = "ddd-record: "
BOARD_WIDTH = 100
BOARD_HEIGHT = 20
BOARD_ORDER = ("waiting", "built", "landed", "building", "proven", "stopped")
BOARD_MARKS = {"waiting": "■", "built": "●", "landed": "▼", "building": "▲", "proven": "✓", "stopped": "✕"}
BOARD_COLUMNS = (("flight", 28), ("state", 10), ("saved", 12), ("note", 44))
BOARD_LABEL = 11
BOARD_TITLE = "✈ FLIGHT CONTROL  "
MOST_UNCHECKED = 4
QUESTION_COLUMNS = (("number", 2), ("question", 52), ("recommended", 42))
FEWEST_FLIGHT_ROWS = 3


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


def fit(text, width):
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width - 1].rstrip() + "…"


def short_saved(saved):
    numbers = re.findall(r"/pull/(\d+)", saved)
    if numbers:
        return "PR " + " ".join(f"#{number}" for number in numbers)
    if saved == "not saved yet":
        return "—"
    return saved


def tally(rows):
    states = [row["state"] for row in rows]
    return " · ".join(f"{states.count(state)} {state}" for state in BOARD_ORDER if state in states) or "no flights"


def board_row(cells):
    return "  ".join(fit(cells[column], width).ljust(width) for column, width in BOARD_COLUMNS).rstrip()


def capped(lines, most, what):
    """At most `most` lines; the last one counts what was left out."""
    if len(lines) <= most:
        return lines
    return lines[:most - 1] + [f"+{len(lines) - most + 1} more {what}"]


def labelled(name, lines):
    return [(name if index == 0 else "").ljust(BOARD_LABEL) + line for index, line in enumerate(lines)]


def question_line(cells):
    return "  ".join(cells[column].ljust(width) for column, width in QUESTION_COLUMNS).rstrip()


def question_table(questions):
    """One numbered row per question, the question beside its recommendation, each wrapped inside its own column."""
    if not questions:
        return []
    widths = dict(QUESTION_COLUMNS)
    lines = [question_line({"number": " #", "question": "ASK YOU", "recommended": "RECOMMENDED"})]
    for number, item in enumerate(questions, start=1):
        if number > 1:
            lines += [" " * 4 + "┄" * (BOARD_WIDTH - 4), ""]
        asked = textwrap.wrap(" ".join(item["question"].split()), widths["question"])
        advice = textwrap.wrap(" ".join(item["recommended"].split()), widths["recommended"])
        for index in range(max(len(asked), len(advice))):
            lines.append(question_line({"number": str(number).rjust(2) if index == 0 else "",
                                        "question": asked[index] if index < len(asked) else "",
                                        "recommended": advice[index] if index < len(advice) else ""}))
    return lines + ["─" * BOARD_WIDTH]


def render_board(reply):
    """The board as one panel of fixed width and at most BOARD_HEIGHT lines; questions are never cut."""
    rows = sorted(reply["flights"], key=lambda row: BOARD_ORDER.index(row["state"]))
    body_width = BOARD_WIDTH - BOARD_LABEL
    questions = question_table(reply["questions"])
    unchecked = capped([fit(item, body_width) for item in reply["unchecked"]], MOST_UNCHECKED, "unchecked") or ["none"]
    frame = 5
    room = max(FEWEST_FLIGHT_ROWS, BOARD_HEIGHT - frame - len(questions) - len(unchecked))
    flights = [board_row({"flight": row["flight"], "state": f"{BOARD_MARKS[row['state']]} {row['state']}",
                          "saved": short_saved(row["saved"]), "note": row["note"]}) for row in rows]
    left_out = tally(rows[room - 1:]) if len(rows) > room else ""
    flights = capped(flights, room, f"flights: {left_out}")
    rule = "─" * BOARD_WIDTH
    counts = tally(rows)
    runway = fit(reply["runway"].replace(", from branch ", " ← "), BOARD_WIDTH - len(BOARD_TITLE) - len(counts) - 2)
    lines = ["```", (BOARD_TITLE + runway).ljust(BOARD_WIDTH - len(counts)) + counts, rule,
             board_row({column: column.upper() for column, _ in BOARD_COLUMNS})]
    lines += flights or ["no flights on this board"]
    lines.append(rule)
    lines += questions + labelled("UNCHECKED", unchecked)
    lines += labelled("EARLIER", [fit(reply["earlier"], body_width)])
    lines.append("```")
    return "\n".join(lines) + "\n"


def render(reply):
    if (reply.get("mode"), reply.get("status")) == ("flight-controller", "board"):
        return render_board(reply)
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
