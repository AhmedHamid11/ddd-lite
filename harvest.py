#!/usr/bin/env python3
"""ddd harvest: gathers retro lessons into the shared learning file and groups them into themes.

Usage: harvest.py lessons [--repo NAME]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning


def lessons(repo):
    data = learning.load()
    lines = [f"{lesson['id']} | {lesson['summary']}" for lesson in data["lessons"]
             if lesson["repo"] == repo]
    lines += [f"{theme['id']} | {theme['fix']}" for theme in data["themes"]
              if theme["status"] == "open" and theme["where"] == "loop"]
    print("\n".join(lines) if lines else "none yet")


def main():
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "lessons":
        repo = arguments[arguments.index("--repo") + 1] if "--repo" in arguments \
            else learning.repo_name()
        lessons(repo)
    else:
        print(__doc__.strip())
        sys.exit(2)


if __name__ == "__main__":
    main()
