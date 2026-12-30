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
LOOP = os.path.join(HERE, "loop.py")
LINT = os.path.join(HERE, "lint.py")
sys.path.insert(0, HERE)
import loop as loop_mod

SPEC_HEAD = """# Title

## Outcome

The card shows the total once.

## Done looks like

- The card shows $1,193.85.
- The export shows the same total.

## Atoms

- The card reads the new total.
- The export reads the new total.

## Ripples

"""
HIGH_RIPPLE = "- high | The export reads the same total | Export uses the new total\n"
LOW_RIPPLE = "- low | One test names the old total | Update the test\n"


class LoopCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, "2026-12-15-card-total")

    def tearDown(self):
        self.tmp.cleanup()

    def loop(self, *arguments):
        buf = io.StringIO()
        old_argv = sys.argv
        sys.argv = [LOOP, arguments[0], self.folder, *arguments[1:]]
        code = 0
        try:
            with contextlib.redirect_stdout(buf):
                loop_mod.main()
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        finally:
            sys.argv = old_argv
        return types.SimpleNamespace(returncode=code, stdout=buf.getvalue(), stderr="")

    def passes(self, *arguments):
        result = self.loop(*arguments)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def refuses(self, expected, *arguments):
        result = self.loop(*arguments)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(expected, result.stdout)

    def write_spec(self, ripples="None\n"):
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, "spec.md"), "w") as spec_file:
            spec_file.write(SPEC_HEAD + ripples)

    def change_outcome(self):
        spec_path = os.path.join(self.folder, "spec.md")
        with open(spec_path) as f:
            text = f.read()
        with open(spec_path, "w") as f:
            f.write(text.replace("shows the total once", "shows the total twice"))

    def reach_clean_ripple(self, ripples=HIGH_RIPPLE + LOW_RIPPLE):
        self.passes("start", "none apply")
        self.write_spec(ripples)
        self.passes("ripple")


class TestGrill(LoopCase):
    def test_start_needs_the_lessons_read(self):
        self.refuses("name the lessons", "start", " ")
        self.passes("start", "none apply")
        self.refuses("already recorded", "start", "none apply")

    def test_each_step_prints_the_ledger_path(self):
        output = self.passes("start", "none apply")
        self.assertIn(f"ledger {os.path.join(self.folder, 'loop.json')}", output)

    def test_no_step_runs_before_start(self):
        self.write_spec()
        self.refuses("begin with loop.py start", "ripple")

    def test_a_serious_question_blocks_the_spec_until_the_user_decides(self):
        self.passes("start", "none apply")
        self.passes("question", "business-rule", "Drop the approval step?", "Keep it.")
        self.write_spec()
        self.refuses("question 1 has no call from the user", "ripple")
        self.passes("decide", "1", "Keep the approval step.")
        self.passes("ripple")

    def test_question_needs_its_text_and_a_recommendation(self):
        self.passes("start", "none apply")
        self.refuses("a question needs", "question", "business-rule", " ", "Keep it.")

    def test_a_question_that_is_not_a_serious_kind_is_refused_and_does_not_block(self):
        self.passes("start", "none apply")
        self.refuses("is not a stop: take your recommendation", "question", "permission", "Should I fix it?", "Yes.")
        self.write_spec()
        self.passes("ripple")

    def test_decide_refuses_an_unknown_or_settled_question(self):
        self.passes("start", "none apply")
        self.refuses("no question 1", "decide", "1", "Fine.")
        self.passes("question", "business-rule", "Count copies?", "No.")
        self.passes("decide", "1", "No.")
        self.refuses("already settled", "decide", "1", "Fine.")


class TestRippleAndBuild(LoopCase):
    def test_bad_spec_is_refused(self):
        self.passes("start", "none apply")
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, "spec.md"), "w") as f:
            f.write("# Title\n\n## Outcome\n\nSomething.\n")
        self.refuses("missing '## Done looks like'", "ripple")

    def test_spec_without_atoms_is_refused(self):
        self.passes("start", "none apply")
        spec_without_atoms = SPEC_HEAD.replace("## Atoms\n\n- The card reads the new total.\n- The export reads the new total.\n\n", "")
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, "spec.md"), "w") as f:
            f.write(spec_without_atoms + "None\n")
        self.refuses("missing '## Atoms'", "ripple")

    def test_build_refused_before_any_ripple(self):
        self.passes("start", "none apply")
        self.write_spec()
        self.refuses("the spec has not been rippled", "build")

    def test_build_is_allowed_after_one_ripple(self):
        self.passes("start", "none apply")
        self.write_spec(HIGH_RIPPLE)
        self.assertIn("ripple recorded; build is allowed", self.passes("ripple"))
        self.passes("build")

    def test_build_refused_when_the_spec_is_newer_than_its_ripple(self):
        self.passes("start", "none apply")
        self.write_spec(HIGH_RIPPLE)
        self.passes("ripple")
        self.write_spec(HIGH_RIPPLE + LOW_RIPPLE)
        self.refuses("the spec changed since its last ripple", "build")
        self.passes("ripple")
        self.passes("build")

    def test_build_refused_when_spec_changed_after_its_ripple(self):
        self.reach_clean_ripple()
        self.change_outcome()
        self.refuses("the spec changed since its last ripple", "build")
        self.passes("ripple")
        self.passes("build")


class TestVerify(LoopCase):
    def test_verify_refused_before_build(self):
        self.reach_clean_ripple()
        self.refuses("build before verify", "verify", "pass")

    def test_failed_check_goes_back_to_build(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.assertIn("back to build", self.passes("verify", "fail"))
        self.refuses("build before verify", "verify", "pass")
        self.passes("build")
        self.assertIn("verified", self.passes("verify", "pass"))

    def test_drift_needs_a_clean_ripple_before_verify_passes(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "drift")
        self.refuses("update the spec and ripple it before verify can pass", "verify", "pass")
        self.write_spec(HIGH_RIPPLE + LOW_RIPPLE + "- low | The build also touched the footer | Footer left as built\n")
        self.assertIn("ripple recorded; verify can pass", self.passes("ripple"))
        self.assertIn("verified", self.passes("verify", "pass"))

    def test_spec_changed_after_build_must_be_recorded_as_drift(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.change_outcome()
        self.refuses("record the difference with verify drift", "verify", "pass")
        self.passes("verify", "drift")
        self.passes("ripple")
        self.assertIn("verified", self.passes("verify", "pass"))

    def test_question_raised_late_blocks_build_and_verify(self):
        self.reach_clean_ripple()
        self.passes("question", "business-rule", "Round the total?", "No, show cents.")
        self.refuses("question 1 has no call from the user", "build")
        self.passes("decide", "1", "No rounding.")
        self.passes("build")
        self.passes("question", "business-rule", "Change the export too?", "No.")
        self.refuses("question 2 has no call from the user", "verify", "pass")

    def test_no_ripple_between_build_and_verify(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.refuses("run verify before another ripple", "ripple")


class TestReadyRecord(LoopCase):
    def record(self, claims=2, impacts=("high", "low"), atoms=2):
        page = os.path.join(self.folder, "x.html")
        with open(page, "w") as f:
            f.write("<html></html>")
        with open(os.path.join(self.folder, "x-spec.json"), "w") as page_spec_file:
            json.dump({"thread": [{"text": "It ran.", "code": "ok"}]}, page_spec_file)
        return {"mode": "loop", "status": "ready", "outcome": "done", "rounds": ["one"],
                "atoms": [{"atom": f"atom {number}", "pr": "a pr"} for number in range(atoms)],
                "claims": [{"claim": f"claim {number}", "evidence": LINT} for number in range(claims)],
                "ripples": [{"case": "a case", "impact": impact, "fix": "a fix"} for impact in impacts],
                "approve": "ok?", "page": page, "thread": self.folder}

    def lint(self, record):
        reply_path = os.path.join(self.tmp.name, "reply.json")
        with open(reply_path, "w") as f:
            f.write("```json\n" + json.dumps(record) + "\n```\n")
        return subprocess.run([sys.executable, LINT, "reply", reply_path], capture_output=True, text=True)

    def test_ready_with_no_ledger_is_rejected(self):
        os.makedirs(self.folder)
        result = self.lint(self.record())
        self.assertEqual(result.returncode, 1)
        self.assertIn("no loop.json beside the thread", result.stdout)

    def test_ready_with_a_thread_without_a_ledger_is_rejected(self):
        os.makedirs(self.folder)
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        record = self.record()
        record["thread"] = self.tmp.name
        result = self.lint(record)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no loop.json beside the thread", result.stdout)

    def test_ready_before_verify_is_rejected(self):
        self.reach_clean_ripple()
        self.passes("build")
        result = self.lint(self.record())
        self.assertEqual(result.returncode, 1)
        self.assertIn("the loop is at 'built', not verified", result.stdout)

    def test_ready_after_a_finished_loop_passes(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        result = self.lint(self.record())
        self.assertEqual(result.stdout.strip(), "ok", result.stdout)

    def test_ready_rejected_when_the_ledger_was_edited_into_nonsense(self):
        self.reach_clean_ripple()
        with open(os.path.join(self.folder, "loop.json"), "w") as f:
            f.write("{not a ledger")
        result = self.lint(self.record())
        self.assertEqual(result.returncode, 1)
        self.assertIn("no loop.json beside the thread", result.stdout)

    def test_ready_needs_a_claim_for_each_done_line(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        result = self.lint(self.record(claims=1))
        self.assertEqual(result.returncode, 1)
        self.assertIn("2 done lines but 1 claims", result.stdout)

    def test_ready_needs_an_atom_entry_for_each_spec_atom(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        result = self.lint(self.record(atoms=1))
        self.assertEqual(result.returncode, 1)
        self.assertIn("the spec lists 2 atoms but the record has 1", result.stdout)

    def test_ready_must_list_every_ripple_high_first(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        result = self.lint(self.record(impacts=("high",)))
        self.assertIn("the spec lists 2 ripples but the record has 1", result.stdout)
        result = self.lint(self.record(impacts=("low", "high")))
        self.assertEqual(result.returncode, 1)
        self.assertIn("ripples: list high impact first", result.stdout)

    def test_ready_rejected_when_spec_changed_after_verify(self):
        self.reach_clean_ripple()
        self.passes("build")
        self.passes("verify", "pass")
        self.change_outcome()
        result = self.lint(self.record())
        self.assertEqual(result.returncode, 1)
        self.assertIn("the spec changed since its last ripple", result.stdout)


if __name__ == "__main__":
    unittest.main()
