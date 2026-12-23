import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KEEPGOING = os.path.join(HERE, "keepgoing.py")
LOOP = os.path.join(HERE, "loop.py")

SPEC = """# Title

## Outcome

Done.

## Done looks like

- It works.

## Atoms

- Do the thing.

## Ripples

None
"""


class KeepGoingCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, "2026-12-15-card-total")
        self.env = dict(os.environ, PLUGIN_DATA=os.path.join(self.tmp.name, "plugin-data"),
                        DDD_HOME=os.path.join(self.tmp.name, "ddd-home"))

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, subcommand, payload):
        return subprocess.run([sys.executable, KEEPGOING, subcommand], env=self.env,
                              input=json.dumps(payload), capture_output=True, text=True)

    def start_loop(self):
        subprocess.run([sys.executable, LOOP, "start", self.folder, "none apply"],
                       capture_output=True, text=True)
        self.hook("record", {"session_id": "s1", "prompt_id": "p1",
                             "tool_response": {"output":
                             f"ok no grill\nledger {self.folder}/loop.json\n"}})

    def stop(self, **fields):
        payload = {"session_id": "s1", "prompt_id": "p1", "stop_hook_active": False,
                   "last_assistant_message": "Started"}
        payload.update(fields)
        return self.hook("stop", payload)

    def verified_loop(self):
        self.start_loop()
        with open(os.path.join(self.folder, "spec.md"), "w") as spec_file:
            spec_file.write(SPEC)
        for step in (("ripple",), ("ripple",), ("build",), ("verify", "pass")):
            subprocess.run([sys.executable, LOOP, step[0], self.folder, *step[1:]],
                           capture_output=True, text=True)


class TestRecord(KeepGoingCase):
    def test_writes_the_ledger_path_under_the_session(self):
        self.start_loop()
        session_file = os.path.join(self.env["PLUGIN_DATA"], "sessions", "s1")
        with open(session_file) as f:
            stored = json.load(f)
        self.assertEqual(stored,
                         {"ledger": os.path.join(self.folder, "loop.json"), "prompt_id": "p1"})

    def test_no_ledger_line_writes_nothing(self):
        self.hook("record", {"session_id": "s1", "tool_response": {"output": "ok nothing\n"}})
        self.assertFalse(os.path.exists(os.path.join(self.env["PLUGIN_DATA"], "sessions")))


class TestStop(KeepGoingCase):
    def blocks(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_prose_halt_with_an_unfinished_loop_is_blocked(self):
        self.start_loop()
        decision = self.blocks(self.stop())
        self.assertEqual(decision["decision"], "block")
        self.assertIn("'planning'", decision["reason"])
        self.assertIn("Keep going", decision["reason"])
        self.assertNotIn("answering", decision["reason"])

    def test_halt_in_a_turn_with_no_loop_step_is_allowed(self):
        self.start_loop()
        self.assertIsNone(self.blocks(self.stop(prompt_id="p2")))

    def reply_message(self, record, before=""):
        import render
        path = os.path.join(self.tmp.name, "reply.json")
        with open(path, "w") as record_file:
            json.dump(record, record_file)
        return before + render.render(record) + "\n" + render.footer(path) + "\n"

    def test_table_padding_and_spacing_are_not_a_mismatch(self):
        self.start_loop()
        record = {"mode": "loop", "status": "questioning",
                  "questions": [{"question": "Push now?", "recommended": "Yes, first"}]}
        message = self.reply_message(record)
        padded = message.replace("| Push now? | Yes, first |", "|   Push now?   |   Yes, first   |").replace("\n\n", "\n")
        self.assertNotEqual(message, padded)
        self.assertIsNone(self.blocks(self.stop(last_assistant_message=padded)))
        changed = message.replace("Yes, first", "No")
        self.assertIn("ONLY", str(self.blocks(self.stop(last_assistant_message=changed))))

    BLOCKED = {"mode": "loop", "status": "blocked", "gap": "g", "question": "q?", "recommended": "r"}

    def test_halt_ending_in_a_valid_record_is_allowed(self):
        self.start_loop()
        self.assertIsNone(self.blocks(self.stop(last_assistant_message=self.reply_message(self.BLOCKED))))

    def test_halt_with_tradeoff_grid_before_blocked_record_is_allowed(self):
        self.start_loop()
        grid = ('| | **A — Replace now** | **B — Shadow first** |\n'
                '|---|---|---|\n'
                '| Ripples | Breaks billing export | Export switches in step 2 |\n'
                '| Impact | **high** | low |\n\n')
        self.assertIsNone(self.blocks(self.stop(last_assistant_message=self.reply_message(self.BLOCKED, grid))))

    def test_halt_ending_in_an_invalid_record_is_blocked(self):
        message = self.reply_message({"mode": "loop", "status": "ready"})
        decision = self.blocks(self.stop(last_assistant_message=message))
        self.assertEqual(decision["decision"], "block")
        self.assertIn("ddd reply failed lint", decision["reason"])

    def test_questioning_record_skips_lint(self):
        message = self.reply_message({"mode": "loop", "status": "questioning"})
        self.assertIsNone(self.blocks(self.stop(last_assistant_message=message)))

    def test_reply_that_differs_from_its_record_is_blocked(self):
        message = self.reply_message(self.BLOCKED).replace("q?", "something else")
        decision = self.blocks(self.stop(last_assistant_message=message))
        self.assertIn("does not match its record", decision["reason"])

    def test_text_after_the_record_line_is_blocked(self):
        message = self.reply_message(self.BLOCKED) + "One more thing.\n"
        decision = self.blocks(self.stop(last_assistant_message=message))
        self.assertIn("nothing may come after", decision["reason"])

    def test_second_halt_in_a_row_is_allowed(self):
        self.start_loop()
        self.assertIsNone(self.blocks(self.stop(stop_hook_active=True)))

    def test_no_session_file_is_allowed(self):
        self.assertIsNone(self.blocks(self.stop()))

    def test_verified_loop_is_allowed(self):
        self.verified_loop()
        self.assertIsNone(self.blocks(self.stop()))

    def test_missing_ledger_is_allowed(self):
        self.start_loop()
        os.remove(os.path.join(self.folder, "loop.json"))
        self.assertIsNone(self.blocks(self.stop()))

    def test_garbage_stdin_exits_zero_with_no_output(self):
        result = subprocess.run([sys.executable, KEEPGOING, "stop"], env=self.env,
                                input="not json at all", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
