#!/usr/bin/env python3
"""ddd shared learning file: lessons and themes in <home>/learning.json, rendered to learning.md."""
import json
import os
import subprocess
import tempfile


def home():
    return os.path.abspath(os.environ.get("DDD_HOME") or os.path.expanduser("~/Documents/ddd"))


def data_path():
    return os.path.join(home(), "learning.json")


def page_path():
    return os.path.join(home(), "learning.md")


def repo_name():
    probe = subprocess.run(["git", "rev-parse", "--path-format=absolute",
                            "--git-common-dir"], capture_output=True, text=True)
    if probe.returncode != 0:
        return "no-repo"
    return os.path.basename(os.path.dirname(probe.stdout.strip()))


def load():
    if not os.path.exists(data_path()):
        return {"lessons": [], "themes": [], "last_harvest": None}
    with open(data_path()) as data_file:
        return json.load(data_file)


def waiting(data):
    return sum(1 for lesson in data["lessons"] if not lesson["harvested"])


def render(data):
    lines = ["# Learning", "", f"Waiting for harvest: {waiting(data)}", ""]
    if data["themes"]:
        lines += ["## Themes", ""]
        for theme in data["themes"]:
            lines.append(f"- {theme['id']} | {theme['where']} | {theme['status']} | "
                         f"{theme['fix']} | lessons: {', '.join(theme['lessons'])}")
        lines.append("")
    repos = {}
    for lesson in data["lessons"]:
        repos.setdefault(lesson["repo"], []).append(lesson)
    for repo in sorted(repos):
        lines += [f"## {repo}", ""]
        for lesson in repos[repo]:
            lines.append(f"- {lesson['id']} — {lesson['date']} — {lesson['summary']}")
            lines += [f"  {line}" for line in lesson["body"]]
        lines.append("")
    return "\n".join(lines) + "\n"


def save(data):
    os.makedirs(home(), exist_ok=True)
    for path, content in ((data_path(), json.dumps(data, indent=1) + "\n"),
                          (page_path(), render(data))):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        with os.fdopen(fd, "w") as tmp_file:
            tmp_file.write(content)
        os.replace(tmp, path)
