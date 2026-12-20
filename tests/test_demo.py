import json
import re
import unittest

from ackdrop import CASES, check
from ackdrop.policies import POLICIES
from web.build import OUT, render


class DemoTests(unittest.TestCase):
    def test_shipped_replays_match_the_harness(self):
        page = OUT.read_text(encoding="utf-8")
        self.assertEqual(page, render())
        block = re.search(r'<script type="application/json" id="reports">(.*?)</script>', page)
        self.assertIsNotNone(block)
        replays = json.loads(block[1])
        self.assertEqual(set(replays), set(CASES))
        for case, reports in replays.items():
            self.assertEqual(set(reports), set(POLICIES))
            for name, result in reports.items():
                self.assertEqual(result, check(POLICIES[name], case))
        self.assertNotIn("<script src=", page)
        self.assertNotIn("fetch(", page)
