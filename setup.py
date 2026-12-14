#!/usr/bin/env python3
"""Environment check. Prints a JSON setup record; exit 1 if any check fails."""
import json
import shutil
import subprocess
import sys


def run(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    return r.returncode, (r.stdout or r.stderr).strip()


def main():
    checks = []

    py = shutil.which("python3")
    if py:
        _, ver = run("python3", "--version")
        checks.append({"name": "python3 resolves", "ok": True, "detail": ver[:80]})
    else:
        checks.append({"name": "python3 resolves", "ok": False,
                       "detail": "not on PATH"})

    code, out = run("git", "rev-parse", "--is-inside-work-tree")
    checks.append({"name": "inside git repo", "ok": out == "true",
                   "detail": "work-tree" if out == "true" else out[:80]})

    code, _ = run("git", "status", "--short")
    checks.append({"name": "git status works", "ok": code == 0,
                   "detail": f"exit {code}"})

    ok = all(c["ok"] for c in checks)
    print(json.dumps({"mode": "setup",
                      "status": "pass" if ok else "fail",
                      "checks": checks}))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
