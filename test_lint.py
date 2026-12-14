import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "lint.py")


def run_lint(*args):
    return subprocess.run([sys.executable, LINT, *args],
                          capture_output=True, text=True)


def write_reply(record, fence="```json"):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    f.write(fence + "\n" + json.dumps(record) + "\n```\n")
    f.close()
    return f.name


class TestReply(unittest.TestCase):
    def test_loop_ready_ok(self):
        rec = {"mode": "loop", "status": "ready", "outcome": "done",
               "rounds": ["one"], "changed": ["lint.py"],
               "claims": [{"claim": "ported", "evidence": LINT}],
               "ripple_fixed": [], "pr": "none", "approve": "ok?"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_ripple_mapped_ok(self):
        rec = {"mode": "ripple", "status": "mapped", "change": "x",
               "hits": [{"case": "a", "fix": "b"}], "checked": ["c"]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_answering_list_ok(self):
        rec = {"mode": "loop", "status": "answering",
               "answer": ["line one", "line two"]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_unknown_key(self):
        rec = {"mode": "loop", "status": "answering",
               "answer": ["x"], "extra": "nope"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("top-level keys", r.stdout)

    def test_wrong_status(self):
        rec = {"mode": "loop", "status": "mapped",
               "answer": ["x"]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a loop variant", r.stdout)

    def test_line_too_long(self):
        rec = {"mode": "loop", "status": "answering",
               "answer": ["x" * 161]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("<=160", r.stdout)

    def test_missing_fence(self):
        rec = {"mode": "loop", "status": "answering", "answer": ["x"]}
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        f.write(json.dumps(rec))
        f.close()
        r = run_lint("reply", f.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("```json", r.stdout)

    def test_nonexistent_path(self):
        rec = {"mode": "loop", "status": "ready", "outcome": "d",
               "rounds": ["1"], "changed": [],
               "claims": [{"claim": "c", "evidence": "/no/such/file"}],
               "ripple_fixed": [], "pr": "n", "approve": "a"}
        path = write_reply(rec)
        r = run_lint("reply", path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("path does not exist", r.stdout)
        r2 = run_lint("reply", path, "--no-paths")
        self.assertEqual(r2.stdout.strip(), "ok", r2.stdout)

    def test_enum_violation(self):
        rec = {"mode": "retro", "status": "recorded",
               "causes": [{"cause": "x", "kind": "not-a-kind"}],
               "lessons": ["l"], "structural_fixes": ["s"]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not in", r.stdout)


if __name__ == "__main__":
    unittest.main()
