import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "lint.py")
sys.path.insert(0, HERE)
import lint


def run_lint(*args):
    buf = io.StringIO()
    old_argv = sys.argv
    sys.argv = [LINT, *args]
    code = 0
    try:
        with contextlib.redirect_stdout(buf):
            lint.main()
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    finally:
        sys.argv = old_argv
    return types.SimpleNamespace(returncode=code, stdout=buf.getvalue(), stderr="")


def write_reply(record, fence="```json"):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    f.write(fence + "\n" + json.dumps(record) + "\n```\n")
    f.close()
    return f.name


def make_page(name="x.html", with_spec=True, page_spec=None):
    folder = tempfile.mkdtemp()
    page = os.path.join(folder, name)
    with open(page, "w") as f:
        f.write("<html></html>")
    if with_spec:
        if page_spec is None:
            page_spec = {"thread": [{"text": "It ran.", "code": "ok"}]}
        with open(os.path.join(folder, "x-spec.json"), "w") as f:
            f.write(json.dumps(page_spec))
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



    def test_cli_smoke(self):
        rec = {"mode": "loop", "status": "questioning",
               "questions": [{"question": "a?", "recommended": "b"}]}
        r = subprocess.run([sys.executable, LINT, "reply", write_reply(rec)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.strip(), "ok")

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
               "lessons": ["l"], "structural_fixes": ["s"], "harvest_due": False}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not in", r.stdout)

    def philosophize_report(self, passes=("question", "delete", "simplify", "speed-up", "automate"),
                            changes=None, fence=True, approve="Approve: Apply the listed changes?"):
        if changes is None:
            changes = [("drop the old export path", "delete", "high"),
                       ("merge the two fee tables", "simplify", "low")]
        lines = ["```"] if fence else []
        lines += ["billing", "Status: reported", "",
                  "Verdict: found fat to cut; nothing needs to come back", "", "Passes"]
        lines += [f"  {p:<11} checked" for p in passes]
        lines += ["", "Changes"]
        for i, (text, pass_name, impact) in enumerate(changes, 1):
            lines += [f"  {i}. {text}", f"     impact: {impact}  pass: {pass_name}"]
        lines += ["", approve]
        if fence:
            lines.append("```")
        return "\n".join(lines) + "\n"

    def write_report(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        f.write(text)
        f.close()
        return f.name

    def test_philosophize_report_ok(self):
        r = run_lint("reply", self.write_report(self.philosophize_report()))
        self.assertEqual(r.stdout.strip(), "ok", r.stdout)

    def test_philosophize_passes_out_of_order_fail(self):
        swapped = ("delete", "question", "simplify", "speed-up", "automate")
        r = run_lint("reply", self.write_report(self.philosophize_report(passes=swapped)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("passes: run all five in order", r.stdout)
        r = run_lint("reply", self.write_report(self.philosophize_report(passes=swapped[:4])))
        self.assertEqual(r.returncode, 1)

    def test_philosophize_changes_out_of_pass_order_fail(self):
        changes = [("merge", "simplify", "low"), ("drop", "delete", "high")]
        r = run_lint("reply", self.write_report(self.philosophize_report(changes=changes)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("changes: list them in pass order", r.stdout)

    def test_philosophize_high_impact_first_within_a_pass(self):
        changes = [("a", "delete", "low"), ("b", "delete", "high")]
        r = run_lint("reply", self.write_report(self.philosophize_report(changes=changes)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("high impact first", r.stdout)

    def test_philosophize_report_needs_code_block(self):
        r = run_lint("reply", self.write_report(self.philosophize_report(fence=False)))
        self.assertEqual(r.returncode, 1)
        self.assertIn("code block", r.stdout)

    def test_philosophize_report_needs_approve_line(self):
        r = run_lint("reply", self.write_report(self.philosophize_report(approve="Ask: apply?")))
        self.assertEqual(r.returncode, 1)
        self.assertIn("approve: missing Approve line", r.stdout)

    def test_philosophize_json_reported_is_rejected(self):
        rec = {"mode": "philosophize", "status": "reported", "target": "billing"}
        r = run_lint("reply", write_reply(rec))
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a philosophize variant", r.stdout)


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



class TestDiff(unittest.TestCase):
    def test_custom_field_prefixes_come_from_repo_config(self):
        with tempfile.TemporaryDirectory() as repo:
            diff_path = os.path.join(repo, "change.diff")
            with open(diff_path, "w") as diff_file:
                diff_file.write("+Total__c = 1\n")
            r = subprocess.run([sys.executable, LINT, "diff", diff_path],
                               cwd=repo, capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "ok", r.stdout)
            with open(os.path.join(repo, ".ddd-config.json"), "w") as cfg:
                json.dump({"custom_field_prefixes": ["CUST", "CMET"]}, cfg)
            r2 = subprocess.run([sys.executable, LINT, "diff", diff_path],
                                cwd=repo, capture_output=True, text=True)
            self.assertEqual(r2.returncode, 1)
            self.assertIn("custom field without domain prefix", r2.stdout)
            with open(diff_path, "w") as diff_file:
                diff_file.write("+CUST__Total__c = 1\n")
            r3 = subprocess.run([sys.executable, LINT, "diff", diff_path],
                                cwd=repo, capture_output=True, text=True)
            self.assertEqual(r3.stdout.strip(), "ok", r3.stdout)


class TestDocSync(unittest.TestCase):
    def test_protocol_modes_match_skills_and_readme(self):
        modes = set(lint.schema().keys())
        skills_dir = os.path.join(HERE, "skills")
        skills = {name for name in os.listdir(skills_dir)
                  if os.path.isfile(os.path.join(skills_dir, name, "SKILL.md"))}
        self.assertEqual(modes, skills)
        with open(os.path.join(HERE, "README.md")) as readme_file:
            readme = readme_file.read()
        import re
        documented = set(re.findall(r"^\| `/ddd:([a-z-]+)` \|", readme, re.MULTILINE))
        self.assertEqual(modes, documented)

if __name__ == "__main__":
    unittest.main()
