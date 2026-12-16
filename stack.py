#!/usr/bin/env python3
"""ddd stack merger. Usage: stack.py merge <pr> [<pr>...] — merges each PR in order."""
import json
import subprocess
import sys


def gh(*arguments):
    result = subprocess.run(["gh", *arguments], capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr.strip() or f"gh {' '.join(arguments)} failed", file=sys.stderr)
        sys.exit(1)
    return result.stdout


def merge(prs):
    heads = []
    for pr in prs:
        view = json.loads(gh("pr", "view", pr, "--json", "headRefName,baseRefName,state"))
        if view["state"] != "OPEN":
            print(f"PR {pr} is {view['state'].lower()}, not open")
            sys.exit(1)
        heads.append(view["headRefName"])
    for i, pr in enumerate(prs):
        for j in range(i + 1, len(prs)):
            later = json.loads(gh("pr", "view", prs[j], "--json", "baseRefName"))
            if later["baseRefName"] == heads[i]:
                gh("pr", "edit", prs[j], "--base", "main")
        gh("pr", "merge", pr, "--merge", "--delete-branch")
        print(f"merged {pr}")


def main():
    arguments = sys.argv[1:]
    if len(arguments) < 2 or arguments[0] != "merge":
        print(__doc__.strip())
        sys.exit(2)
    merge(arguments[1:])


if __name__ == "__main__":
    main()
