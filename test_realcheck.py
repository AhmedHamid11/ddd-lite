import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REALCHECK = os.path.join(HERE, "realcheck.py")

FAKE_DEVIN = """#!/usr/bin/env python3
import os, sys, time
if os.environ.get("DEVIN_SLEEP"):
    time.sleep(float(os.environ["DEVIN_SLEEP"]))
args = sys.argv[1:]
with open(args[args.index("--export") + 1], "w") as f: f.write("{}")
print("fake devin ran in " + os.getcwd())
sys.exit(int(os.environ.get("DEVIN_EXIT", "0")))
"""


class RealCheckCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        devin_path = os.path.join(self.tmp.name, "devin")
        with open(devin_path, "w") as devin_file:
            devin_file.write(FAKE_DEVIN)
        os.chmod(devin_path, 0o755)
        self.out = os.path.join(self.tmp.name, "out")
        self.env = dict(os.environ, DDD_AGENT="devin", PATH=self.tmp.name + ":" + os.environ["PATH"])

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, **extra_env):
        return subprocess.run([sys.executable, REALCHECK, "do the thing", self.out],
                              env={**self.env, **extra_env}, capture_output=True, text=True)

    def test_saves_stdout_and_the_export_and_mirrors_the_exit_code(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(os.path.join(self.out, "stdout.txt")) as f:
            stdout = f.read()
        self.assertIn("fake devin ran", stdout)
        self.assertTrue(os.path.exists(os.path.join(self.out, "run.json")))

    def test_nonzero_exit_mirrors(self):
        result = self.run_check(DEVIN_EXIT="3")
        self.assertEqual(result.returncode, 3)

    def test_agent_override_picks_claude(self):
        claude_path = os.path.join(self.tmp.name, "claude")
        with open(claude_path, "w") as claude_file:
            claude_file.write("#!/usr/bin/env python3\nprint('fake claude ran')\n")
        os.chmod(claude_path, 0o755)
        result = self.run_check(DDD_AGENT="claude")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(os.path.join(self.out, "run.json")) as export_file:
            self.assertIn("fake claude ran", export_file.read())

    def test_timeout_exits_one(self):
        result = subprocess.run([sys.executable, REALCHECK, "slow", self.out,
                                 "--minutes", "0.001"],
                                env={**self.env, "DEVIN_SLEEP": "5"},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("did not finish", result.stdout)


if __name__ == "__main__":
    unittest.main()
