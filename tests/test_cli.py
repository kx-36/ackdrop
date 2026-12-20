import json
import subprocess
import sys
import unittest
from importlib.util import find_spec

from ackdrop import check
from ackdrop.policies import retry


class CommandTests(unittest.TestCase):
    @staticmethod
    def invoke(*args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "ackdrop", *args],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

    def test_failing_run_exports_replay(self):
        result = self.invoke("check", "retry", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), check(retry))

    def test_successful_run(self):
        result = self.invoke("check", "examples.my_agent:act", "--case", "twins")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("PASS"), 3)

    def test_invalid_name(self):
        result = self.invoke("check", "misspelled")
        self.assertEqual(result.returncode, 2)
        self.assertIn("module:function", result.stderr)

    @unittest.skipUnless(find_spec("langgraph"), "optional LangGraph example")
    def test_langgraph_retries_run_against_the_same_oracle(self):
        from examples.langgraph_retry import blind, keyed

        self.assertEqual(check(blind), check(retry))
        self.assertTrue(check(keyed, "twins")["ok"])
        self.assertFalse(check(keyed, "ignored")["ok"])
