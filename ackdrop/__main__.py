"""Small CLI. No subcommand prints the reference matrix without failing CI."""

import argparse
import json
import sys
from contextlib import nullcontext, redirect_stdout
from importlib import import_module

from . import __version__
from .lab import CASES, Agent, check
from .policies import POLICIES


def resolve(name: str) -> Agent:
    if name in POLICIES:
        return POLICIES[name]
    module, sep, attr = name.partition(":")
    if not sep or not module or not attr:
        raise ValueError("Use a built-in policy or trusted module:function")
    fn = getattr(import_module(module), attr)
    if not callable(fn):
        raise TypeError("Expected a callable taking (intent, mail)")
    return fn


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description="Test a policy against ambiguous send timeouts.")
    cli.add_argument("--version", action="version", version=f"ackdrop {__version__}")
    subs = cli.add_subparsers(dest="command")
    probe = subs.add_parser("check", help="Return 1 when any trial fails.")
    probe.add_argument("agent", help=", ".join(POLICIES) + " or trusted module:function")
    probe.add_argument("--case", default="basic", choices=CASES)
    probe.add_argument("--json", action="store_true", help="Write an ackdrop/v1 replay to stdout")
    args = cli.parse_args(argv)
    if not args.command:
        print("".join(f"{name:<10}" for name in ("policy", *CASES)).rstrip())
        for name, policy in POLICIES.items():
            cells = ["pass" if check(policy, case)["ok"] else "fail" for case in CASES]
            print(f"{name:<10}" + "".join(f"{cell:<10}" for cell in cells).rstrip())
        print("\nTry  python -m ackdrop check retry  or  python -m ackdrop check request")
        return 0

    # A policy can print diagnostics both at import time and during a trial.
    # Keep stdout a single JSON document for pipes and the local replay viewer.
    with redirect_stdout(sys.stderr) if args.json else nullcontext():
        try:
            agent = resolve(args.agent)
        except (AttributeError, ValueError, ImportError, TypeError) as exc:
            cli.error(str(exc))
        report = check(agent, args.case)
    if args.json:
        json.dump(report, sys.stdout, indent=2)
        print()
    else:
        for run in report["runs"]:
            status = "PASS" if run["ok"] else "FAIL"
            detail = ", ".join(run["issues"])
            print(f"{status}  {run['world']:<8}  deliveries={run['deliveries']}  {detail}".rstrip())
            for event in run["events"]:
                print(
                    f"      {event['intent']}  {event['op']:<6} key={event['key'] or '-'}  "
                    f"new={event['effect'] or '-':<3}  saw={event['saw']}"
                )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
