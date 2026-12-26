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


def board(flights, questions=(), unchecked=()):
    return {"mode": "flight-controller", "status": "board", "runway": "solar sandbox, from branch landing/sandbox",
            "preflight": "matches main", "flights": list(flights), "earlier": "none", "unchecked": list(unchecked),
            "questions": list(questions), "ledger": "/tmp/flight.json"}


def flight(name, state, saved="not saved yet", note=""):
    return {"flight": name, "state": state, "saved": saved, "note": note}


class TestBoard(unittest.TestCase):
    def test_a_long_board_stays_inside_its_height_and_width(self):
        flights = [flight(f"flight {number} " + "long name " * 6, "building", note="note " * 30) for number in range(40)]
        lines = render.render(board(flights, unchecked=["thing " * 40] * 9)).splitlines()
        self.assertEqual((lines[0], lines[-1]), ("```", "```"))
        self.assertLessEqual(len(lines) - 2, render.BOARD_HEIGHT)
        self.assertLessEqual(max(len(line) for line in lines), render.BOARD_WIDTH)
        self.assertIn("more flights: ", "\n".join(lines))
        self.assertIn("more unchecked", "\n".join(lines))

    def test_every_flight_is_shown_or_counted(self):
        text = render.render(board([flight(f"flight {number}", "building") for number in range(40)]))
        shown = text.count("▲ building")
        left_out = int(text.split("+")[1].split(" more flights")[0])
        self.assertEqual(shown + left_out, 40)

    def test_flights_that_wait_on_someone_come_first(self):
        text = render.render(board([flight("slow one", "building"), flight("done one", "proven"),
                                    flight("asks you", "waiting", note="which style?")]))
        self.assertLess(text.index("asks you"), text.index("slow one"))
        self.assertLess(text.index("slow one"), text.index("done one"))
        self.assertIn("1 waiting · 1 building · 1 proven", text)

    def test_a_question_to_the_user_is_never_cut(self):
        question, recommended = "Which style? " + "really " * 30, "Short links " + "truly " * 30
        text = render.render(board([flight("asks you", "waiting")],
                                   questions=[{"question": question, "recommended": recommended}]))
        table = [line for line in text.split("RECOMMENDED\n")[1].split("─")[0].splitlines() if "┄" not in line]
        split_at = 2 + 2 + 52 + 2
        self.assertEqual(" ".join(" ".join(line[:split_at] for line in table).split()), "1 " + " ".join(question.split()))
        self.assertEqual(" ".join(" ".join(line[split_at:] for line in table).split()), " ".join(recommended.split()))

    def test_questions_are_numbered_rows_with_the_recommendation_beside_each(self):
        text = render.render(board([flight("asks you", "waiting")],
                                   questions=[{"question": "Build it next?", "recommended": "After the test"},
                                              {"question": "Stop refreshing?", "recommended": "Yes"}]))
        self.assertRegex(text, r"\n #  ASK YOU +RECOMMENDED\n 1  Build it next\? +After the test\n    ┄+\n\n 2  Stop refreshing\? +Yes\n─")
        self.assertLessEqual(max(len(line) for line in text.splitlines()), render.BOARD_WIDTH)

    def test_a_pr_link_shrinks_to_its_number(self):
        text = render.render(board([flight("links", "built", saved="https://github.com/a/b/pull/41")]))
        self.assertIn("PR #41", text)
        self.assertNotIn("github.com", text)

    def test_an_empty_board_still_renders(self):
        text = render.render(board([]))
        self.assertIn("no flights", text)
        self.assertIn("UNCHECKED  none", text)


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
