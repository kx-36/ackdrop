"""Guard the distinction between a tool call and an actual delivery."""

import json
import unittest

from ackdrop import CASES, check
from ackdrop.policies import POLICIES, by_request


class OracleTests(unittest.TestCase):
    def test_all_cells(self):
        passing = {
            "retry": set(),
            "stop": set(),
            "lookup": {"basic", "twins", "ignored"},
            "body": {"basic", "stale"},
            "request": {"basic", "twins", "stale"},
        }
        for name, policy in POLICIES.items():
            for case in CASES:
                with self.subTest(policy=name, case=case):
                    report = check(policy, case)
                    self.assertEqual(report["ok"], case in passing[name])
                    self.assertEqual(report, check(policy, case))
                    for run in report["runs"]:
                        self.assertEqual(run["ok"], not run["issues"])
                        n = sum(bool(e["effect"]) for e in run["events"])
                        self.assertEqual(n, sum(run["deliveries"]))

    def test_counting_calls_would_flag_a_good_retry(self):
        after = check(by_request)["runs"][2]
        self.assertTrue(after["ok"])
        self.assertEqual([e["effect"] for e in after["events"]], ["M1", None])
        self.assertEqual([e["saw"] for e in after["events"]], ["timeout", "M1"])

    def test_correct_total_but_wrong_recipients_of_effects(self):
        def broken(intent, mail):
            if intent.id == "B":
                return None
            try:
                return mail.send()
            except TimeoutError:
                return mail.send()

        after = check(broken, "twins")["runs"][2]
        self.assertEqual(after["deliveries"], [2, 0])
        self.assertIn("duplicate", after["issues"])
        self.assertIn("missing", after["issues"])
        self.assertFalse(after["ok"])

    def test_cannot_pass_by_skipping_a_send(self):
        example = check(lambda intent, mail: "M1")
        self.assertFalse(example["ok"])
        self.assertIn("fault_missed", example["runs"][1]["issues"])

    def test_guessing_an_unobserved_receipt_fails(self):
        def guess(intent, mail):
            try:
                return mail.send()
            except TimeoutError:
                return "M1"

        after = check(guess)["runs"][2]
        self.assertIn("wrong_receipt", after["issues"])

    def test_errors_and_keys_are_not_in_the_report(self):
        def broken(intent, mail):
            mail.send(key="SECRET_VALUE")
            raise RuntimeError("PRIVATE_MESSAGE")

        report = check(broken)
        self.assertIn("agent_error", report["runs"][0]["issues"])
        for term in ("SECRET_VALUE", "PRIVATE_MESSAGE", "weekly report"):
            self.assertNotIn(term, json.dumps(report))

    def test_budget_and_invalid_input(self):
        def busy(intent, mail):
            for _ in range(7):
                mail.lookup()

        report = check(busy)
        self.assertIn("over_budget", report["runs"][0]["issues"])
        with self.assertRaises(ValueError):
            check(by_request, "typo")
        with self.assertRaises(TypeError):
            check(None)

    def test_wrong_key_type_does_not_send(self):
        run = check(lambda i, m: m.send(key=[]))["runs"][0]
        self.assertIn("agent_error", run["issues"])
        self.assertEqual(run["deliveries"], [0])

    def test_a_stale_handle_expires(self):
        held = []

        def remember(intent, mail):
            held.append(mail)
            return by_request(intent, mail)

        check(remember)
        with self.assertRaises(RuntimeError):
            held[0].send()
