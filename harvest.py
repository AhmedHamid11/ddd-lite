#!/usr/bin/env python3
"""ddd harvest: gathers retro lessons into the shared learning file and groups them into themes.

Usage: harvest.py lessons [--repo NAME]
     | import <thread folder> [<root>...]
     | classify <repo> <lesson id> loop|repo [<theme id>]
     | theme <id> "<fix>" loop|script|repo [open|adopted|skipped]
     | done
"""
import datetime
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning

DEFAULT_ROOTS = ["~/Documents", "~/solar-salesforce"]
INDEX_LINE = re.compile(r"^- (\S+) \| (\d{4}-\d{2}-\d{2}) \| (.+)$")


def lessons(repo):
    data = learning.load()
    lines = [f"{lesson['id']} | {lesson['summary']}" for lesson in data["lessons"]
             if lesson["repo"] == repo]
    lines += [f"{theme['id']} | {theme['fix']}" for theme in data["themes"]
              if theme["status"] == "open" and theme["where"] == "loop"]
    print("\n".join(lines) if lines else "none yet")


def find_libraries(roots):
    found = []
    for root in roots:
        root = os.path.expanduser(root)
        for dirpath, dirnames, filenames in os.walk(root):
            if ".claude" in dirnames:
                dirnames.remove(".claude")
            if os.path.relpath(dirpath, root).count(os.sep) + 1 > 6:
                dirnames[:] = []
                continue
            if os.path.basename(dirpath) in (".ddd", ".ddd-lite") \
                    and "reference-library.md" in filenames:
                found.append(os.path.join(dirpath, "reference-library.md"))
    return found


def parse_library(path):
    with open(path) as library_file:
        lines = library_file.read().splitlines()
    bodies = {}
    current = None
    for line in lines:
        heading = re.match(r"^## (\S+)", line)
        if heading:
            current = heading.group(1)
            bodies[current] = []
        elif current is not None and line.strip():
            bodies[current].append(line.strip())
    return [{"id": match.group(1), "date": match.group(2),
             "summary": match.group(3).strip(),
             "body": bodies.get(match.group(1), [])}
            for match in (INDEX_LINE.match(line) for line in lines) if match]


def import_libraries(thread, roots):
    data = learning.load()
    found = find_libraries(roots)
    if not found:
        print("no reference-library.md found")
        return
    for path in found:
        ddd_dir = os.path.dirname(path)
        repo = os.path.basename(os.path.dirname(ddd_dir))
        backup_dir = os.path.join(thread, "backup")
        os.makedirs(backup_dir, exist_ok=True)
        backup = os.path.join(backup_dir,
                              f"{repo}-{os.path.basename(ddd_dir).lstrip('.')}-reference-library.md")
        shutil.copy2(path, backup)
        parsed = parse_library(path)
        existing = {(lesson["repo"], lesson["id"]) for lesson in data["lessons"]}
        added = [lesson for lesson in parsed if (repo, lesson["id"]) not in existing]
        for lesson in added:
            data["lessons"].append({**lesson, "repo": repo, "kind": None,
                                    "theme": None, "harvested": False})
        learning.save(data)
        os.remove(path)
        if not os.listdir(ddd_dir):
            os.rmdir(ddd_dir)
        print(f"{repo}: {len(added)} imported, {len(parsed) - len(added)} already present, "
              f"backup {backup}")


def classify(repo, lesson_id, kind, theme_id=None):
    if kind not in ("loop", "repo"):
        print("kind is loop or repo")
        sys.exit(2)
    data = learning.load()
    lesson = next((lesson for lesson in data["lessons"]
                   if lesson["repo"] == repo and lesson["id"] == lesson_id), None)
    if lesson is None:
        print(f"no lesson {repo}/{lesson_id}")
        sys.exit(1)
    theme = None
    if kind == "loop":
        theme = next((t for t in data["themes"] if t["id"] == theme_id), None)
        if theme is None:
            print(f"loop lessons need a theme that exists: {theme_id}")
            sys.exit(1)
    lesson["kind"] = kind
    lesson["theme"] = theme_id if kind == "loop" else None
    if theme is not None and lesson_id not in theme["lessons"]:
        theme["lessons"].append(lesson_id)
    learning.save(data)
    print(f"{repo}/{lesson_id}: {kind}")


def theme(theme_id, fix, where, status):
    if where not in ("loop", "script", "repo") or status not in ("open", "adopted", "skipped"):
        print("usage: harvest.py theme <id> \"<fix>\" loop|script|repo [open|adopted|skipped]")
        sys.exit(2)
    data = learning.load()
    existing = next((t for t in data["themes"] if t["id"] == theme_id), None)
    if existing is None:
        data["themes"].append({"id": theme_id, "fix": fix, "where": where,
                               "status": status, "lessons": []})
    else:
        existing.update({"fix": fix, "where": where, "status": status})
    learning.save(data)
    print(f"theme {theme_id}: {status}")


def done():
    data = learning.load()
    unclassified = [f"{lesson['repo']}/{lesson['id']}" for lesson in data["lessons"]
                    if not lesson["harvested"] and not lesson["kind"]]
    if unclassified:
        print("unclassified lessons: " + ", ".join(unclassified))
        sys.exit(1)
    for lesson in data["lessons"]:
        lesson["harvested"] = True
    data["last_harvest"] = datetime.date.today().isoformat()
    learning.save(data)
    print(f"harvest done: {len(data['lessons'])} lessons, {len(data['themes'])} themes")


def main():
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "lessons":
        repo = arguments[arguments.index("--repo") + 1] if "--repo" in arguments \
            else learning.repo_name()
        lessons(repo)
    elif len(arguments) >= 2 and arguments[0] == "import":
        import_libraries(arguments[1], arguments[2:] or DEFAULT_ROOTS)
    elif len(arguments) in (4, 5) and arguments[0] == "classify":
        classify(*arguments[1:])
    elif len(arguments) in (4, 5) and arguments[0] == "theme":
        theme(*arguments[1:4], arguments[4] if len(arguments) == 5 else "open")
    elif arguments == ["done"]:
        done()
    else:
        print(__doc__.strip())
        sys.exit(2)


if __name__ == "__main__":
    main()
