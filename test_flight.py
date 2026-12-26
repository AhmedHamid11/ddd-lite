import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FLIGHT = os.path.join(HERE, "flight.py")
sys.path.insert(0, HERE)
import flight as flight_mod
import lint
import loop as loop_mod


class FlightCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, "flights", "2026-12-23-pricing")

    def tearDown(self):
        self.tmp.cleanup()

    def flight(self, *arguments):
        buf = io.StringIO()
        old_argv = sys.argv
        sys.argv = [FLIGHT, arguments[0], self.folder, *arguments[1:]]
        code = 0
        try:
            with contextlib.redirect_stdout(buf):
                flight_mod.main()
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        finally:
            sys.argv = old_argv
        return types.SimpleNamespace(returncode=code, stdout=buf.getvalue(), stderr="")

    def open_runway(self):
        return self.flight("open", "the solar sandbox", "landing/sandbox", "matches landing/sandbox on every part")

    def thread(self, name, state, with_page=False):
        folder = os.path.join(self.tmp.name, "threads", name)
        os.makedirs(folder)
        loop_mod.write_ledger(folder, {"lessons": "none apply", "questions": [], "rounds": [],
                                       "rounds_at_drift": None, "state": state})
        if with_page:
            with open(os.path.join(folder, "x.html"), "w") as page_file:
                page_file.write("<html></html>")
        return folder

    def set_loop_state(self, folder, state):
        ledger = loop_mod.read_ledger(folder)
        ledger["state"] = state
        loop_mod.write_ledger(folder, ledger)

    def fly_to_built(self, name, *touches):
        self.assertEqual(self.flight("takeoff", name, f"please do {name}", *touches).returncode, 0)
        thread = self.thread(name.replace(" ", "-"), "built")
        result = self.flight("built", name, thread, "https://example.com/pr/1")
        self.assertEqual(result.returncode, 0, result.stdout)
        return thread

    def fly_to_proven(self, name):
        thread = self.fly_to_built(name)
        self.assertEqual(self.flight("land", name).returncode, 0)
        self.set_loop_state(thread, "verified")
        with open(os.path.join(thread, "x.html"), "w") as page_file:
            page_file.write("<html></html>")
        result = self.flight("prove", name)
        self.assertEqual(result.returncode, 0, result.stdout)

    def board_record(self):
        self.assertEqual(self.flight("board").returncode, 0)
        with open(os.path.join(self.folder, "board.json")) as board_file:
            return json.load(board_file)


class TestOrder(FlightCase):
    def test_takeoff_needs_an_open_runway(self):
        result = self.flight("takeoff", "quick price off", "default quick price to off")
        self.assertEqual(result.returncode, 1)
        self.assertIn("begin with flight.py open", result.stdout)

    def test_runway_opens_once(self):
        self.assertEqual(self.open_runway().returncode, 0)
        self.assertEqual(self.open_runway().returncode, 1)

    def test_flight_names_are_unique(self):
        self.open_runway()
        self.flight("takeoff", "quick price off", "default quick price to off")
        result = self.flight("takeoff", "quick price off", "again")
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", result.stdout)

    def test_land_before_built_is_refused(self):
        self.open_runway()
        self.flight("takeoff", "quick price off", "default quick price to off")
        result = self.flight("land", "quick price off")
        self.assertEqual(result.returncode, 1)
        self.assertIn("at 'building', not 'built'", result.stdout)

    def test_built_needs_a_loop_that_has_built(self):
        self.open_runway()
        self.flight("takeoff", "quick price off", "default quick price to off")
        still_planning = self.thread("planning", "planning")
        self.assertIn("still planning", self.flight("built", "quick price off", still_planning, "none: no remote").stdout)
        no_loop = os.path.join(self.tmp.name, "empty")
        os.makedirs(no_loop)
        self.assertIn("no loop ledger", self.flight("built", "quick price off", no_loop, "none: no remote").stdout)

    def test_built_needs_where_the_code_is_saved(self):
        self.open_runway()
        self.flight("takeoff", "quick price off", "default quick price to off")
        result = self.flight("built", "quick price off", self.thread("quick", "built"), "on my machine")
        self.assertEqual(result.returncode, 1)
        self.assertIn("a PR link, or 'none: <why>'", result.stdout)

    def test_prove_before_land_is_refused(self):
        self.open_runway()
        self.fly_to_built("quick price off")
        self.assertEqual(self.flight("prove", "quick price off").returncode, 1)

    def test_prove_needs_a_verified_loop_and_a_page(self):
        self.open_runway()
        thread = self.fly_to_built("quick price off")
        self.flight("land", "quick price off")
        result = self.flight("prove", "quick price off")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not verified", result.stdout)
        self.set_loop_state(thread, "verified")
        result = self.flight("prove", "quick price off")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no x.html", result.stdout)
        with open(os.path.join(thread, "x.html"), "w") as page_file:
            page_file.write("<html></html>")
        self.assertEqual(self.flight("prove", "quick price off").returncode, 0)

    def test_a_waiting_flight_cannot_land_until_go(self):
        self.open_runway()
        self.fly_to_built("adders at cost")
        self.flight("wait", "adders at cost", "Tick every adder at cost in production?")
        result = self.flight("land", "adders at cost")
        self.assertEqual(result.returncode, 1)
        self.assertIn("waits for", result.stdout)
        self.assertEqual(self.flight("go", "adders at cost").returncode, 0)
        self.assertEqual(self.flight("land", "adders at cost").returncode, 0)

    def test_unknown_flight_lists_the_known_ones(self):
        self.open_runway()
        self.flight("takeoff", "quick price off", "default quick price to off")
        result = self.flight("land", "quick price")
        self.assertEqual(result.returncode, 1)
        self.assertIn("'quick price off'", result.stdout)

    def test_wrong_argument_count_prints_usage(self):
        self.assertEqual(self.flight("land").returncode, 2)


class TestTakeoff(FlightCase):
    def test_takeoff_prints_the_brief_with_the_ask_and_the_limits(self):
        self.open_runway()
        result = self.flight("takeoff", "quick price off", "Default quick price to off", "lwc/wizard")
        self.assertEqual(result.returncode, 0)
        self.assertIn('The ask, in the user\'s words: "Default quick price to off"', result.stdout)
        self.assertIn("a new branch from `landing/sandbox`", result.stdout)
        self.assertIn("never write to the solar sandbox or to production", result.stdout)
        self.assertIn("no other flight in the air names your files", result.stdout)
        self.assertIn("Do not verify yet", result.stdout)

    def test_takeoff_tells_the_controller_to_start_the_worker_on_a_lower_model(self):
        self.open_runway()
        result = self.flight("takeoff", "quick price off", "Default quick price to off", "lwc/wizard")
        before_the_brief = result.stdout.split("Brief for")[0]
        self.assertIn("worker model: lower than your own", before_the_brief)
        self.assertIn("Never your own model", before_the_brief)

    def test_takeoff_warns_about_a_flight_in_the_air_on_the_same_files(self):
        self.open_runway()
        self.flight("takeoff", "roof type first", "move roof type", "lwc/wizard/wizard.html", "lwc/engine")
        result = self.flight("takeoff", "phase and brand", "merge the steps", "lwc/wizard")
        self.assertIn("shares lwc/wizard/wizard.html with 'roof type first' (building)", result.stdout)
        self.assertIn("'roof type first' is changing lwc/wizard/wizard.html", result.stdout)

    def test_a_landed_flight_is_no_longer_a_neighbour(self):
        self.open_runway()
        self.fly_to_built("roof type first", "lwc/wizard")
        self.flight("land", "roof type first")
        result = self.flight("takeoff", "phase and brand", "merge the steps", "lwc/wizard")
        self.assertNotIn("shares", result.stdout)

    def test_similar_names_are_not_the_same_path(self):
        self.assertFalse(flight_mod.paths_overlap("lwc/wizard", "lwc/wizardStyles"))
        self.assertTrue(flight_mod.paths_overlap("lwc/wizard/", "lwc/wizard/a.js"))


class TestLanding(FlightCase):
    def test_land_lists_the_earlier_landings_to_recheck(self):
        self.open_runway()
        self.fly_to_built("stepper")
        self.fly_to_built("direct links")
        first = self.flight("land", "stepper")
        self.assertIn("this is the first landing", first.stdout)
        second = self.flight("land", "direct links")
        self.assertIn("check these earlier landings are still on the runway: 'stepper'", second.stdout)

    def test_stopping_a_landed_flight_says_to_take_it_off(self):
        self.open_runway()
        self.fly_to_built("stepper")
        self.flight("land", "stepper")
        self.assertIn("take it back off the runway", self.flight("stop", "stepper", "the user dropped it").stdout)


class TestBoard(FlightCase):
    def test_board_record_comes_from_the_ledger_and_passes_lint(self):
        self.open_runway()
        self.fly_to_built("stepper")
        self.flight("takeoff", "adders at cost", "mark adders at cost")
        self.flight("wait", "adders at cost", "Tick every adder at cost in production?")
        record = self.board_record()
        self.assertEqual(record["flights"], [
            {"flight": "stepper", "state": "built", "saved": "https://example.com/pr/1", "note": ""},
            {"flight": "adders at cost", "state": "waiting", "saved": "not saved yet",
             "note": "Tick every adder at cost in production?"}])
        self.assertEqual(record["runway"], "the solar sandbox, from branch landing/sandbox")
        self.assertEqual(lint.reply_errors(json.dumps(record)), [])

    def test_a_board_that_differs_from_the_ledger_fails_lint(self):
        self.open_runway()
        self.fly_to_built("stepper")
        record = self.board_record()
        record["flights"][0]["state"] = "proven"
        errors = lint.reply_errors(json.dumps(record))
        self.assertTrue(any("differ from the ledger" in error for error in errors), errors)

    def test_a_board_older_than_the_ledger_fails_lint(self):
        self.open_runway()
        self.fly_to_built("stepper")
        record = self.board_record()
        self.flight("land", "stepper")
        errors = lint.reply_errors(json.dumps(record))
        self.assertTrue(any("run flight.py board again" in error for error in errors), errors)

    def test_a_board_question_in_hard_words_fails_lint(self):
        self.open_runway()
        self.fly_to_built("stepper")
        record = self.board_record()
        record["questions"] = [{"question": "Deploy the endpoint now?", "recommended": "Yes"}]
        record["unchecked"] = ["nobody has looked at " + "the very long list of " * 5 + "things yet"]
        errors = lint.reply_errors(json.dumps(record))
        self.assertTrue(any('say "release" instead of "deploy"' in error for error in errors), errors)
        self.assertTrue(any("unchecked[0]" in error and "max 20" in error for error in errors), errors)
        record["questions"] = [{"question": "Release it now?", "recommended": "Yes. I back up your data first."}]
        record["unchecked"] = ["nobody has opened the stepper on the sandbox yet"]
        self.assertEqual(lint.reply_errors(json.dumps(record)), [])

    def test_a_wait_reason_in_hard_words_is_refused(self):
        self.open_runway()
        self.flight("takeoff", "direct links", "copy links on each section")
        refused = self.flight("wait", "direct links", "which payload to send")
        self.assertEqual(refused.returncode, 1)
        self.assertIn('say "data sent" instead of "payload"', refused.stdout)
        self.assertEqual(self.flight("wait", "direct links", "which link style to use").returncode, 0)

    def test_a_finished_flight_shows_once_then_becomes_a_count(self):
        self.open_runway()
        self.fly_to_proven("stepper")
        first = self.board_record()
        self.assertEqual([row["state"] for row in first["flights"]], ["proven"])
        self.assertEqual(self.board_record()["flights"], first["flights"])
        self.flight("takeoff", "direct links", "copy links on each section")
        later = self.board_record()
        self.assertEqual([row["flight"] for row in later["flights"]], ["direct links"])
        self.assertEqual(later["earlier"], "1 proven and 0 stopped, shown on an earlier board")
        self.assertEqual(lint.reply_errors(json.dumps(later)), [])

    def test_status_reads_back_every_flight(self):
        self.open_runway()
        self.fly_to_built("stepper")
        result = self.flight("status")
        self.assertIn("built: 'stepper'", result.stdout)
        self.assertIn("the solar sandbox, from branch landing/sandbox", result.stdout)


if __name__ == "__main__":
    unittest.main()
