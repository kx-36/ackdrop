import unittest

from ackdrop import check
from ackdrop.policies import by_body, by_request, lookup, retry, stop


def counts(agent, case):
    return [run["deliveries"] for run in check(agent, case)["runs"]]


class ContractTests(unittest.TestCase):
    def test_same_observation_different_effects(self):
        clean, early, late = check(retry)["runs"]
        self.assertTrue(clean["ok"])
        self.assertEqual(early["events"][0]["saw"], "timeout")
        self.assertEqual(late["events"][0]["saw"], "timeout")
        self.assertEqual(early["deliveries"], [1])
        self.assertEqual(late["deliveries"], [2])
        self.assertIn("duplicate", late["issues"])

    def test_lost_request_versus_unknown_outcome(self):
        _, early, late = check(stop)["runs"]
        self.assertEqual(early["deliveries"], [0])
        self.assertEqual(late["deliveries"], [1])
        self.assertIn("missing", early["issues"])
        self.assertIn("unconfirmed", late["issues"])
        self.assertFalse(late["ok"])

    def test_two_intents_one_body(self):
        self.assertEqual(counts(by_body, "twins"), [[1, 0]] * 3)
        self.assertEqual(counts(by_request, "twins"), [[1, 1]] * 3)

    def test_different_guarantees(self):
        self.assertTrue(check(lookup, "ignored")["ok"])
        self.assertFalse(check(by_request, "ignored")["ok"])
        self.assertTrue(check(by_request, "stale")["ok"])
        self.assertFalse(check(lookup, "stale")["ok"])


if __name__ == "__main__":
    unittest.main()
