#!/usr/bin/env python3
"""ddd-lite retro writer. Subcommands: add <lesson-id> <summary> <body...> [--file PATH]."""
import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint

LESSON_ID_PATTERN = re.compile(r"^[a-z0-9-]+$")
INDEX_HEADER = "# Reference library — index"


def default_library_path():
    probe = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
    if probe.returncode != 0:
        return None
    return os.path.join(probe.stdout.strip(), ".ddd-lite",
                        "reference-library.md")


def parse_add_arguments(arguments):
    library_path = None
    positional = []
    remaining = list(arguments)
    while remaining:
        token = remaining.pop(0)
        if token == "--file":
            if not remaining:
                return None, None, "missing value for --file"
            library_path = remaining.pop(0)
        else:
            positional.append(token)
    if len(positional) < 3:
        return None, None, ("usage: retro.py add <lesson-id> \"<summary>\" "
                            "\"<body line>\" [\"<body line>\" ...] [--file PATH]")
    return library_path, positional, None


def build_updated_content(original_lines, lesson_id, summary, body_lines, today):
    index_line = f"- {lesson_id} | {today} | {summary}"
    entry_lines = [f"## {lesson_id} — {today}"] + list(body_lines)
    insert_at = len(original_lines)
    for i, line in enumerate(original_lines):
        if re.match(r"^## ", line):
            insert_at = i
            break
    updated = original_lines[:insert_at] + [index_line] + original_lines[insert_at:]
    while updated and not updated[-1].strip():
        updated.pop()
    updated.append("")
    updated += entry_lines
    return updated


def run_add(arguments):
    library_path, positional, parse_error = parse_add_arguments(arguments)
    if parse_error:
        print(parse_error)
        sys.exit(2)
    lesson_id, summary, body_lines = positional[0], positional[1], positional[2:]
    if not LESSON_ID_PATTERN.match(lesson_id):
        print(f"bad lesson id: {lesson_id} (lowercase letters, digits, dashes only)")
        sys.exit(1)
    if library_path is None:
        library_path = default_library_path()
        if library_path is None:
            print("not in a git repo; pass --file PATH")
            sys.exit(1)
    original_content = None
    if os.path.exists(library_path):
        original_content = open(library_path).read()
        original_lines = original_content.splitlines()
    else:
        original_lines = [INDEX_HEADER]
    index_ids = [l.split(" | ")[0][2:] for l in original_lines
                 if re.match(r"^- ", l)]
    if lesson_id in index_ids:
        print(f"duplicate lesson id: {lesson_id}")
        sys.exit(1)
    today = datetime.date.today().isoformat()
    updated_lines = build_updated_content(original_lines, lesson_id, summary,
                                          body_lines, today)
    library_directory = os.path.dirname(os.path.abspath(library_path))
    library_directory_existed = os.path.isdir(library_directory)
    os.makedirs(library_directory, exist_ok=True)
    open(library_path, "w").write("\n".join(updated_lines) + "\n")
    errors = lint.reflib_errors(library_path)
    if errors:
        if original_content is None:
            os.remove(library_path)
            if not library_directory_existed:
                os.rmdir(library_directory)
        else:
            open(library_path, "w").write(original_content)
        print("\n".join(errors))
        sys.exit(1)
    print(f"ok {library_path}")


def main():
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "add":
        run_add(arguments[1:])
    else:
        print("usage: retro.py add <lesson-id> \"<summary>\" \"<body line>\" "
              "[\"<body line>\" ...] [--file PATH]")
        sys.exit(2)


if __name__ == "__main__":
    main()
