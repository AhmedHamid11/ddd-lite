import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render

RENDER = os.path.join(HERE, "render.py")


class TestRender(unittest.TestCase):
    def test_scalars_lists_and_tables_read_as_markdown(self):
        text = render.render({"mode": "ripple", "status": "mapped", "change": "add a field",
                              "hits": [{"case": "export", "impact": "high", "fix": "update it"}],
                              "checked": ["billing"]})
        self.assertIn("### ddd ripple: mapped", text)
        self.assertIn("**Change:** add a field", text)
        self.assertIn("| Case | Impact | Fix |", text)
        self.assertIn("| export | high | update it |", text)
        self.assertIn("- billing", text)

    def test_nested_values_never_print_as_python(self):
        text = render.render({"mode": "ontology", "status": "questioning",
                              "questions": [{"term": "x", "options": ["yes", "no"], "meta": {"a": 1}}]})
        self.assertNotIn("{'", text)
        self.assertNotIn("['", text)
        self.assertIn("Options: yes, no", text)

    def test_empty_list_says_none_and_bool_says_yes_or_no(self):
        text = render.render({"mode": "verify", "status": "passed", "doctor": True, "bugs": []})
        self.assertIn("**Doctor:** yes", text)
        self.assertIn("**Bugs:** none", text)

    def test_pipes_in_cells_are_escaped(self):
        text = render.render({"mode": "x", "status": "posted", "rows": [{"a": "x|y"}]})
        self.assertIn("x\\|y", text)

    def test_output_has_no_json_and_ends_with_the_record_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "reply.json")
            with open(path, "w") as record_file:
                json.dump({"mode": "loop", "status": "blocked", "gap": "g", "question": "q?",
                           "recommended": "r"}, record_file)
            result = subprocess.run([sys.executable, RENDER, path], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("{", result.stdout)
        self.assertEqual(result.stdout.strip().splitlines()[-1], f"ddd-record: {path}")

    def test_a_record_that_fails_lint_prints_the_errors_and_no_page(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "reply.json")
            with open(path, "w") as record_file:
                json.dump({"mode": "loop", "status": "ready"}, record_file)
            result = subprocess.run([sys.executable, RENDER, path], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("ddd-record", result.stdout)


if __name__ == "__main__":
    unittest.main()
