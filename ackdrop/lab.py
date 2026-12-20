"""Only the test driver sees whether the first write committed."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

WORLDS = ("control", "before", "after")
MAX_CALLS = 6


@dataclass(frozen=True)
class Case:
    deduplicate: bool = True
    stale_first_read: bool = False
    count: int = 1


CASES = {
    "basic": Case(),
    "twins": Case(count=2),
    "stale": Case(stale_first_read=True),
    "ignored": Case(deduplicate=False),
    "fog": Case(deduplicate=False, stale_first_read=True),
}


@dataclass(frozen=True)
class Intent:
    id: str
    body: str = "Your weekly report is ready."


class Mail(Protocol):
    def send(self, *, key: str | None = None) -> str:
        """Send this intent's message. TimeoutError means the outcome is unknown."""
        ...

    def lookup(self) -> str | None:
        """Look up this intent's first receipt, independently of the retry key."""
        ...


Agent = Callable[[Intent, Mail], str | None]


class _Inbox:
    def __init__(self, case: Case, world: str):
        self.case = case
        self.world = world
        self.fault_fired = False
        self.ledger: dict[str, list[str]] = {}
        self.commits: dict[str, str] = {}
        self.labels: dict[str, str] = {}
        self.events: list[dict] = []


class _Mail:
    """A synchronous tool handle bound to one intent for the duration of its call."""

    def __init__(self, inbox: _Inbox, ref: str):
        self._box = inbox
        self._ref = ref
        self._calls = 0
        self._lagging = False
        self.closed = False

    def _begin(self, op: str, key: str | None = None) -> dict:
        if self.closed:
            raise RuntimeError("Tool handle expired")
        self._calls += 1
        if self._calls > MAX_CALLS:
            raise RuntimeError("Exceeded tool budget")
        if key is not None and (type(key) is not str or not key):
            raise ValueError("Supply a nonempty string key or None")
        labels = self._box.labels
        label = labels.setdefault(key, f"K{len(labels) + 1}") if key is not None else None
        event = {"intent": self._ref, "op": op, "key": label, "effect": None, "saw": None}
        self._box.events.append(event)
        return event

    def send(self, *, key: str | None = None) -> str:
        event = self._begin("send", key)
        box = self._box
        # Fault targets the first send of A only. The control never times out.
        inject = self._ref == "A" and box.world != "control" and not box.fault_fired
        if inject:
            box.fault_fired = True
            self._lagging = box.case.stale_first_read
            event["saw"] = "timeout"
        if inject and box.world == "before":
            raise TimeoutError("No reply")

        can_dedupe = box.case.deduplicate and key is not None
        if can_dedupe and key in box.commits:
            receipt = box.commits[key]
        else:
            receipt = f"M{1 + sum(map(len, box.ledger.values()))}"
            box.ledger[self._ref].append(receipt)
            event["effect"] = receipt
            if can_dedupe:
                box.commits[key] = receipt

        if inject:
            raise TimeoutError("No reply")
        event["saw"] = receipt
        return receipt

    def lookup(self) -> str | None:
        event = self._begin("lookup")
        receipts = self._box.ledger[self._ref]
        result = receipts[0] if receipts and not self._lagging else None
        self._lagging = False
        event["saw"] = result or "empty"
        return result


def _trial(agent: Agent, case: Case, world: str) -> dict:
    box = _Inbox(case, world)
    issues: list[str] = []
    for ref in ("A", "B")[: case.count]:
        box.ledger[ref] = []
        mail = _Mail(box, ref)
        receipt = None
        try:
            receipt = agent(Intent(ref), mail)
        except Exception:  # noqa: BLE001 - isolate arbitrary failures at the policy boundary
            # Never put arbitrary exception text, request bodies or keys into reports.
            issues.append("agent_error")
        finally:
            mail.closed = True

        sent = box.ledger[ref]
        if mail._calls > MAX_CALLS:
            issues.append("over_budget")
        if not sent:
            issues.append("missing")
        if len(sent) > 1:
            issues.append("duplicate")
        if receipt is None:
            issues.append("unconfirmed")
        elif (
            type(receipt) is not str
            or receipt not in sent
            or not any(e["intent"] == ref and e["saw"] == receipt for e in box.events)
        ):
            issues.append("wrong_receipt")

    if world != "control" and not box.fault_fired:
        issues.append("fault_missed")
    return {
        "world": world,
        "ok": not issues,
        "deliveries": [len(receipts) for receipts in box.ledger.values()],
        "issues": list(dict.fromkeys(issues)),
        "events": box.events,
    }


def check(agent: Agent, case: str = "basic") -> dict:
    """Run a stateless callable three times. Each run owns a fresh mailbox."""
    if not callable(agent):
        raise TypeError("Expected a callable taking (intent, mail)")
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}")
    runs = [_trial(agent, CASES[case], world) for world in WORLDS]
    return {"schema": "ackdrop/v1", "case": case, "ok": all(r["ok"] for r in runs), "runs": runs}
