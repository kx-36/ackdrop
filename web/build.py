"""Run at the repo root with python -m web.build [--check]."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from ackdrop import CASES, check
from ackdrop.lab import MAX_CALLS
from ackdrop.policies import POLICIES

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "docs" / "index.html"


def render():
    results = {
        case: {name: check(policy, case) for name, policy in POLICIES.items()} for case in CASES
    }
    rules = {"max_calls": MAX_CALLS, "cases": {key: asdict(case) for key, case in CASES.items()}}
    source = (HERE / "template.html").read_text(encoding="utf-8")
    return (
        source.replace("/*style*/", (HERE / "style.css").read_text(encoding="utf-8"))
        .replace("/*validator*/", (HERE / "validate.js").read_text(encoding="utf-8"))
        .replace("/*rules*/", json.dumps(rules, separators=(",", ":")))
        .replace("/*app*/", (HERE / "app.js").read_text(encoding="utf-8"))
        .replace("/*runs*/", json.dumps(results, separators=(",", ":")).replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--check", action="store_true", help="Exit 1 when the demo needs rebuilding")
    if arg.parse_args().check:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != render():
            raise SystemExit("Demo is out of date. Run python -m web.build")
    else:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(render(), encoding="utf-8")
    print("25 paired reports, 75 trials, docs/index.html")
