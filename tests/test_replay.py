"""Check that the browser can replay the Python oracle and reject contradictions."""

import json
import re
import shutil
import subprocess
import unittest
from copy import deepcopy
from dataclasses import asdict

from ackdrop import CASES, check
from ackdrop.lab import MAX_CALLS
from ackdrop.policies import POLICIES, by_request, lookup
from web.build import OUT


class ReplayTests(unittest.TestCase):
    def test_embedded_contracts_match_the_oracle(self):
        page = OUT.read_text(encoding="utf-8")
        rules = re.search(r'<script type="application/json" id="rules">(.*?)</script>', page)
        self.assertIsNotNone(rules)
        self.assertEqual(
            json.loads(rules[1]),
            {"max_calls": MAX_CALLS, "cases": {key: asdict(case) for key, case in CASES.items()}},
        )

    @unittest.skipUnless(shutil.which("node"), "Node required only for viewer checks")
    def test_browser_checks_observations_and_effects_per_intent(self):
        def skipped(_intent, _mail):
            return None

        def noisy(intent, mail):
            mail.lookup()
            return by_request(intent, mail)

        def broken(_intent, mail):
            for _ in range(MAX_CALLS + 1):
                mail.lookup()

        def wrong(_intent, mail):
            try:
                mail.send()
            except TimeoutError:
                pass
            return "guessed"

        def double_read(intent, mail):
            try:
                return mail.send(key=intent.id)
            except TimeoutError:
                return mail.lookup() or mail.lookup() or mail.send(key=intent.id)

        agents = [*POLICIES.values(), skipped, noisy, broken, wrong, double_read]
        valid = [check(agent, case) for agent in agents for case in CASES]
        invalid = []
        # A lost reply alone is never an observed receipt.
        lost = check(by_request)
        lost["runs"][2]["events"].pop()
        invalid.append(lost)
        # A stale lookup cannot deliver a receipt on the first read.
        stale = check(lookup, "stale")
        stale["runs"][2]["events"][1]["saw"] = "M1"
        invalid.append(stale)
        for edit in (
            {"saw": "M2"},
            {"saw": "timeout"},
            {"key": "K12"},
            {"key": "unredacted"},
            {"op": "lookup"},
            {"effect": None},
        ):
            report = check(by_request)
            report["runs"][0]["events"][0].update(edit)
            invalid.append(report)
        reverse = check(by_request, "twins")
        reverse["runs"][0]["events"].reverse()
        invalid.append(reverse)
        alias = check(by_request, "twins")
        alias["runs"][0]["events"][1]["key"] = "K1"
        invalid.append(alias)
        fake_contract = check(by_request)
        fake_contract["case"] = "ignored"
        invalid.append(fake_contract)
        tampered = deepcopy(valid[0])
        tampered["runs"][2]["issues"] = ["missing"]
        invalid.append(tampered)
        mixed = check(by_request)
        mixed["runs"][1]["events"][0]["note"] = "private"
        invalid.append(mixed)
        source = OUT.read_text(encoding="utf-8")
        validator = re.search(r'<script id="validator">(.*?)</script>', source, flags=re.DOTALL)
        self.assertIsNotNone(validator)
        rules = json.loads(
            re.search(r'<script type="application/json" id="rules">(.*?)</script>', source)[1]
        )
        script = (
            validator[1]
            + """
const [rules, reports] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(reports.map(report=>validReport(report, rules))));
"""
        )
        result = subprocess.run(
            ["node", "--input-type=commonjs", "-e", script],
            input=json.dumps([rules, valid + invalid]).encode(),
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertEqual(json.loads(result.stdout), [True] * len(valid) + [False] * len(invalid))
