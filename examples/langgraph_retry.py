"""Real LangGraph node retries against a simulated mail tool. No model required."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from ackdrop import Intent, Mail


class State(TypedDict):
    intent_id: str
    receipt: str


def _invoke(intent: Intent, mail: Mail, *, keyed: bool) -> str:
    def deliver(state: State) -> dict:
        receipt = mail.send(key=state["intent_id"] if keyed else None)
        return {"receipt": receipt}

    graph = StateGraph(State)
    graph.add_node(
        "deliver",
        deliver,
        retry_policy=RetryPolicy(
            max_attempts=2, initial_interval=0, jitter=False, retry_on=TimeoutError
        ),
    )
    graph.add_edge(START, "deliver")
    graph.add_edge("deliver", END)
    output = graph.compile().invoke({"intent_id": intent.id, "receipt": ""})
    return output["receipt"]


def blind(intent: Intent, mail: Mail) -> str:
    return _invoke(intent, mail, keyed=False)


def keyed(intent: Intent, mail: Mail) -> str:
    return _invoke(intent, mail, keyed=True)
