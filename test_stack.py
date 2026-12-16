import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STACK = os.path.join(HERE, "stack.py")

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["GH_LOG"]
args = sys.argv[1:]
with open(log, "a") as f:
    f.write(" ".join(args) + "\\n")
if args[:2] == ["pr", "view"]:
    views = json.loads(os.environ["GH_VIEWS"])
    pr = args[2]
    want = args[4].split(",")
    out = {k: views[pr][k] for k in want if k in views[pr]}
    print(json.dumps(out))
elif args[:2] == ["pr", "merge"] and os.environ.get("GH_FAIL_MERGE"):
    print("boom", file=sys.stderr)
    sys.exit(1)
"""


class StackCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.tmp.name, "gh.log")
        gh_path = os.path.join(self.tmp.name, "gh")
        with open(gh_path, "w") as gh_file:
            gh_file.write(FAKE_GH)
        os.chmod(gh_path, 0o755)
        self.env = dict(os.environ, PATH=self.tmp.name + ":" + os.environ["PATH"],
                        GH_LOG=self.log)

    def tearDown(self):
        self.tmp.cleanup()

    def merge(self, views, *prs, fail=False):
        env = dict(self.env, GH_VIEWS=json.dumps(views))
        if fail:
            env["GH_FAIL_MERGE"] = "1"
        return subprocess.run([sys.executable, STACK, "merge", *prs], env=env,
                              capture_output=True, text=True)

    def calls(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def views(self):
        return {"1": {"headRefName": "a1", "baseRefName": "main", "state": "OPEN"},
                "2": {"headRefName": "a2", "baseRefName": "a1", "state": "OPEN"},
                "3": {"headRefName": "a3", "baseRefName": "a2", "state": "OPEN"}}

    def test_later_prs_are_retargeted_before_each_merge(self):
        result = self.merge(self.views(), "1", "2", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls()
        self.assertEqual(result.stdout.strip().splitlines(), ["merged 1", "merged 2", "merged 3"])
        self.assertLess(calls.index("pr edit 2 --base main"), calls.index("pr merge 1 --merge --delete-branch"))
        self.assertLess(calls.index("pr edit 3 --base main"), calls.index("pr merge 2 --merge --delete-branch"))

    def test_pr_not_open_stops_before_merging(self):
        views = self.views()
        views["2"]["state"] = "CLOSED"
        result = self.merge(views, "1", "2")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(any(c.startswith("pr merge") for c in self.calls()))

    def test_a_failed_merge_stops_the_stack(self):
        result = self.merge(self.views(), "1", "2", "3", fail=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("boom", result.stderr)
        self.assertEqual([c for c in self.calls() if c.startswith("pr merge")],
                         ["pr merge 1 --merge --delete-branch"])


if __name__ == "__main__":
    unittest.main()
