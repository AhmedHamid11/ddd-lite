#!/usr/bin/env python3
"""ddd retro writer. Subcommand: add <lesson-id> "<summary>" "<body line>"..."""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning

LESSON_ID_PATTERN = re.compile(r"^[a-z0-9-]+$")
HARVEST_AT = 50


def run_add(arguments):
    if len(arguments) < 3:
        print("usage: retro.py add <lesson-id> \"<summary>\" \"<body line>\" [\"<body line>\" ...]")
        sys.exit(2)
    lesson_id, summary, body_lines = arguments[0], arguments[1], arguments[2:]
    if not LESSON_ID_PATTERN.match(lesson_id):
        print(f"bad lesson id: {lesson_id} (lowercase letters, digits, dashes only)")
        sys.exit(1)
    if len(body_lines) > 8:
        print(f"body {len(body_lines)} lines, max 8")
        sys.exit(1)
    data = learning.load()
    repo = learning.repo_name()
    if any(lesson["id"] == lesson_id and lesson["repo"] == repo
           for lesson in data["lessons"]):
        print(f"duplicate lesson: {repo}/{lesson_id}")
        sys.exit(1)
    data["lessons"].append({"id": lesson_id, "date": datetime.date.today().isoformat(),
                            "repo": repo, "summary": summary, "body": body_lines,
                            "kind": None, "theme": None, "harvested": False})
    learning.save(data)
    print(f"ok {learning.page_path()}")
    if learning.waiting(data) >= HARVEST_AT:
        print(f"harvest due: {learning.waiting(data)} lessons wait; tell the user to run /ddd:harvest")


def main():
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "add":
        run_add(arguments[1:])
    else:
        print("usage: retro.py add <lesson-id> \"<summary>\" \"<body line>\" [\"<body line>\" ...]")
        sys.exit(2)


if __name__ == "__main__":
    main()
