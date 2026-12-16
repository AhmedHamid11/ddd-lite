import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "lint.py")
RETRO = os.path.join(HERE, "retro.py")


def run_lint(*args):
    return subprocess.run([sys.executable, LINT, *args],
                          capture_output=True, text=True)


def run_retro(*args, cwd=None):
    return subprocess.run([sys.executable, RETRO, *args],
                          capture_output=True, text=True, cwd=cwd)


def write_reply(record, fence="```json"):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    f.write(fence + "\n" + json.dumps(record) + "\n```\n")
    f.close()
    return f.name


def make_page(name="x.html", with_spec=True, page_spec=None):
    folder = tempfile.mkdtemp()
    page = os.path.join(folder, name)
    open(page, "w").write("<html></html>")
    if with_spec:
        if page_spec is None:
            page_spec = {"thread": [{"text": "It ran.", "code": "ok"}]}
        open(os.path.join(folder, "x-spec.json"), "w").write(json.dumps(page_spec))
    return page


def write_spec(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
    f.write(text)
    f.close()
    return f.name


GOOD_SPEC = """# Title

## Outcome

The card shows the total once.

## Done looks like

- The card shows $1,193.85.

## Atoms

- The card reads the new total.
- The export reads the new total.

## Ripples

- high | The export reads the same total | Export uses the new total
- low | One test names the old total | Update the test
"""


class TestReply(unittest.TestCase):
    def test_record_over_4000_chars_fails(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "x" * 160, "recommended": "y"}] * 22}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("record >4000 chars", r.stdout)
        rec["questions"] = [{"question": "x" * 160, "recommended": "y"}] * 15
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_ripple_needs_high_or_low_impact(self):
        rec = {"mode": "ripple", "status": "mapped", "change": "x",
               "hits": [{"case": "a", "impact": "medium", "fix": "b"}], "checked": []}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("medium not in high,low", r.stdout)
        del rec["hits"][0]["impact"]
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("impact", r.stdout)

    def test_page_with_no_picture_or_output_fails(self):
        rec = {"mode": "x", "status": "posted", "fixed": "f", "before": "b", "after": "a",
               "page": make_page(page_spec={"thread": [{"text": "Trust me."}]})}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no picture and no real output", r.stdout)

    def test_page_with_a_picture_passes(self):
        rec = {"mode": "x", "status": "posted", "fixed": "f", "before": "b", "after": "a",
               "page": make_page(page_spec={"thread": [{"text": "See.", "image": {"src": "a.png", "alt": "a"}}]})}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_proof_without_page_fails(self):
        rec = {"mode": "loop", "status": "ready", "outcome": "done",
               "rounds": ["one"], "atoms": [{"atom": "a", "pr": "none"}],
               "claims": [{"claim": "ported", "evidence": LINT}],
               "ripples": [], "approve": "ok?"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("top-level keys", r.stdout)

    def test_page_none_with_a_reason_passes(self):
        rec = {"mode": "verify", "status": "passed", "doctor": True,
               "claims": [{"claim": "c", "evidence": LINT}], "bugs": [], "cleanup": "none",
               "page": "none: docs only, nothing runs"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)
        rec["page"] = "none:"
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)

    def test_verify_passed_needs_page(self):
        rec = {"mode": "verify", "status": "passed", "doctor": True,
               "claims": [{"claim": "c", "evidence": LINT}], "bugs": [], "cleanup": "none"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        rec["page"] = make_page()
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_page_must_be_html(self):
        rec = {"mode": "x", "status": "posted", "page": LINT,
               "fixed": "f", "before": "b", "after": "a"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("expected page, an x .html file", r.stdout)

    def test_page_without_spec_fails(self):
        rec = {"mode": "x", "status": "posted", "page": make_page(with_spec=False),
               "fixed": "f", "before": "b", "after": "a"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no x-spec.json beside the page", r.stdout)

    def test_ripple_mapped_ok(self):
        rec = {"mode": "ripple", "status": "mapped", "change": "x",
               "hits": [{"case": "a", "impact": "low", "fix": "b"}], "checked": ["c"]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)


    def test_questioning_list_ok(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "a?", "recommended": "b"}]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_unknown_key(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "a", "recommended": "b"}], "extra": "nope"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("top-level keys", r.stdout)

    def test_wrong_status(self):
        rec = {"mode": "loop", "status": "mapped",
               "questions": [{"question": "a", "recommended": "b"}]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a loop variant", r.stdout)

    def test_line_too_long(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "x" * 161, "recommended": "y"}]}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("<=160", r.stdout)

    def test_missing_fence(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "a", "recommended": "b"}]}
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        f.write(json.dumps(rec))
        f.close()
        r = run_lint("reply", f.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("```json", r.stdout)

    def test_nonexistent_path(self):
        rec = {"mode": "loop", "status": "ready", "outcome": "d",
               "rounds": ["1"], "atoms": [{"atom": "a", "pr": "n"}],
               "claims": [{"claim": "c", "evidence": "/no/such/file"}],
               "ripples": [], "approve": "a", "page": make_page(), "thread": tempfile.gettempdir()}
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


class TestSpec(unittest.TestCase):
    def test_good_spec_ok(self):
        r = run_lint("spec", write_spec(GOOD_SPEC))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_ripples_none_ok(self):
        r = run_lint("spec", write_spec(GOOD_SPEC.split("## Ripples")[0] + "## Ripples\n\nNone\n"))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_missing_outcome_done_and_ripples_fail(self):
        r = run_lint("spec", write_spec("# Title\n\n## Outcome\n\n## Done looks like\n\nSoon.\n"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing '## Outcome'", r.stdout)
        self.assertIn("missing '## Done looks like'", r.stdout)
        self.assertIn("missing '## Ripples'", r.stdout)

    def test_spec_without_atoms_fails(self):
        spec = GOOD_SPEC.replace("## Atoms\n\n- The card reads the new total.\n- The export reads the new total.\n\n", "")
        r = run_lint("spec", write_spec(spec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing '## Atoms'", r.stdout)

    def test_ripple_line_without_impact_fails(self):
        r = run_lint("spec", write_spec(GOOD_SPEC + "- The export breaks\n"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("bad ripple line", r.stdout)


class TestRetro(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.library_path = os.path.join(self.tmp.name, ".ddd",
                                         "reference-library.md")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_creates_valid_library(self):
        r = run_retro("add", "first-lesson", "did a thing",
                      "body line one", "--file", self.library_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"ok {self.library_path}", r.stdout)
        check = run_lint("reflib", self.library_path)
        self.assertEqual(check.stdout.strip(), "ok", check.stdout)

    def test_second_add_appends_in_order(self):
        run_retro("add", "first-lesson", "did a thing", "body one",
                  "--file", self.library_path)
        r = run_retro("add", "second-lesson", "did another", "body two",
                      "--file", self.library_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = open(self.library_path).read().splitlines()
        index = [l for l in lines[:lines.index(next(
            l for l in lines if l.startswith("## ")))] if l.startswith("- ")]
        self.assertEqual(len(index), 2)
        self.assertTrue(index[0].startswith("- first-lesson | "))
        self.assertTrue(index[1].startswith("- second-lesson | "))
        self.assertTrue(any(l.startswith("## first-lesson — ") for l in lines))
        self.assertTrue(any(l.startswith("## second-lesson — ") for l in lines))

    def test_duplicate_id_rejected(self):
        run_retro("add", "first-lesson", "did a thing", "body one",
                  "--file", self.library_path)
        before = open(self.library_path).read()
        r = run_retro("add", "first-lesson", "different", "other body",
                      "--file", self.library_path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicate", r.stdout)
        self.assertEqual(open(self.library_path).read(), before)

    def test_too_many_body_lines_restores_file(self):
        run_retro("add", "first-lesson", "did a thing", "body one",
                  "--file", self.library_path)
        before = open(self.library_path).read()
        body = [f"line {i}" for i in range(9)]
        r = run_retro("add", "second-lesson", "too long", *body,
                      "--file", self.library_path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("max 8", r.stdout)
        self.assertEqual(open(self.library_path).read(), before)

    def test_bad_id_not_created(self):
        r = run_retro("add", "Bad Id", "nope", "body",
                      "--file", self.library_path)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(self.library_path))

    def test_failed_first_write_leaves_no_folder(self):
        r = run_retro("add", "first-lesson", "too long", *[f"line {i}" for i in range(9)],
                      "--file", self.library_path)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(os.path.dirname(self.library_path)))

    def test_default_path_uses_git_toplevel(self):
        repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(repo)
        subprocess.run(["git", "init"], cwd=repo,
                       capture_output=True, check=True)
        r = run_retro("add", "first-lesson", "did a thing", "body one",
                      cwd=repo)
        expected = os.path.join(repo, ".ddd", "reference-library.md")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(expected))
        check = run_lint("reflib", expected)
        self.assertEqual(check.stdout.strip(), "ok", check.stdout)


if __name__ == "__main__":
    unittest.main()
