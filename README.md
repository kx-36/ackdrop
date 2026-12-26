# AckDrop

**Two send calls. One receipt. How many emails actually arrived?**

[Try the inbox](https://kx-36.github.io/ackdrop/?lang=en) · [Play five rounds](https://kx-36.github.io/ackdrop/?mode=quiz&lang=en) · [中文说明](README.zh-CN.md) · [LangGraph example](#langgraph-example)

[![In both simulations, the agent retries and gets a receipt. One inbox has one email and the other has two.](docs/preview.png)](https://kx-36.github.io/ackdrop/?lang=en&case=basic&policy=retry)

AckDrop is a small Python test harness for the retry code around an AI agent's tools. It runs your handler against a simulated mailbox. On the first send the agent sees the same `TimeoutError("No reply")` in two worlds. In one, the request never arrived. In the other, the email arrived and only its receipt was lost.

Each run starts with an empty inbox. A passing run must deliver **one message per user request** and return the matching receipt that the handler actually observed. A no-fault control catches policies that break ordinary sends.

## Download one file

With Python 3.10+, download [ackdrop.pyz](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop.pyz) and run `python3 ackdrop.pyz check request --case twins --json > report.json`. Open the [offline viewer](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop.html) and choose **Open local JSON**. Change `request` to `retry` to reproduce the duplicate. Everything runs locally.

For your own handler, install the [wheel](https://github.com/kx-36/ackdrop/releases/download/v0.1.1/ackdrop-0.1.1-py3-none-any.whl) in a virtual environment with `python3 -m pip install ./ackdrop-0.1.1-py3-none-any.whl` or use the checkout below. The [release](https://github.com/kx-36/ackdrop/releases/tag/v0.1.1) includes checksums.

## Run it in a minute

Python 3.10+ and a checkout are enough. The reference policies run offline without an API key, a model, or any extra packages.

```sh
git clone https://github.com/kx-36/ackdrop.git
cd ackdrop
python3 -m ackdrop
python3 -m ackdrop check retry
```

The last command deliberately exits with code 1. The summary below omits individual calls.

```text
PASS  control   deliveries=[1]
PASS  before    deliveries=[1]
FAIL  after     deliveries=[2]  duplicate
```

Now run `python3 -m ackdrop check request`. Both retries use the original request ID. In the standard inbox the second call can recover the first receipt without creating another delivery. Change the server assumption with `--case ignored` and watch it fail again.

## Bring your own policy

Edit [examples/my_agent.py](examples/my_agent.py). The handler takes a user intent and a simulated tool. Keep the same intent ID when retrying.

```python
from ackdrop import check

def act(intent, mail):
    try:
        return mail.send(key=intent.id)
    except TimeoutError:
        return mail.lookup() or mail.send(key=intent.id)

assert check(act, "twins")["ok"]
```

```sh
python3 -m ackdrop check examples.my_agent:act --case twins --json > report.json
```

With `--json`, ordinary Python print calls from your module and handler go to stderr. Keep stderr separate from the report. User diagnostics can contain private data.

Open the [replay page](https://kx-36.github.io/ackdrop/) or double-click [docs/index.html](docs/index.html). Select **Open local JSON** to inspect your report. The viewer reads files locally and imports only `ackdrop/v1` reports up to 64 KiB. The viewer recomputes visible mailbox effects from the event order, keys, faults and lookup rules. It keeps your previous view if the file contradicts those observations. A replay cannot establish what code ran or what value the handler actually returned. The built-in replays come from Python runs. No inference takes place in the browser.

The CLI returns `0` for success, `1` for a failed trial, and `2` for invalid arguments. The printed matrix is informational. To run from another project, install this checkout with `python3 -m pip install .` or use its Python API. The examples live in this repository.

## Five contracts

| Case | What changes | A trap to try |
| --- | --- | --- |
| [basic](https://kx-36.github.io/ackdrop/?case=basic&policy=retry) | Keys work and reads are current. | A blind retry can send twice. |
| [twins](https://kx-36.github.io/ackdrop/?case=twins&policy=body) | A and B request the same text on purpose. Only A times out. | A key derived from text merges two real requests. |
| [stale](https://kx-36.github.io/ackdrop/?case=stale&policy=lookup) | The first read after a timeout is empty. | “Check first” can still duplicate the email. |
| [ignored](https://kx-36.github.io/ackdrop/?case=ignored&policy=request) | The service ignores keys. Lookups are current. | A stable client key alone cannot prevent duplicates. |
| [fog](https://kx-36.github.io/ackdrop/?case=fog&policy=lookup) | The service ignores keys and the first read is stale. | All five built-ins fail. Can you write a sixth? |

Keys identify sends for deduplication. Separately, the fake mailbox attaches the request ID to each delivery so `mail.lookup()` can retrieve the first receipt for **this intent**. Only the first read after the injected timeout can be stale. That bound belongs to this simulation. A real backend might have no such bound.

## LangGraph example

[examples/langgraph_retry.py](examples/langgraph_retry.py) uses LangGraph's real node retry policy with two attempts. It runs a single node with a fake tool, without a model. Tested with LangGraph 1.3.5 and Python 3.12.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'langgraph==1.3.5'
python -m ackdrop check examples.langgraph_retry:blind
python -m ackdrop check examples.langgraph_retry:keyed
```

The first check intentionally fails in the lost-reply trial. The second passes under the standard contract. This tests the handler's interaction with a retry policy. It makes no general claim about the framework.

## Scope and safety

- Use a stateless synchronous handler. The mailbox resets between trials. Your module globals do not. AckDrop executes **trusted local Python** in your process. It cannot sandbox your code, disable your other tools or stop an infinite loop. Replace all real senders before testing.
- Each tool handle permits six calls per intent. A handler exception, an unobserved receipt or a skipped fault fails the trial. Stopping for human review may be the safest real action. Here it counts as unfinished.
- Reports use key aliases and synthetic receipts. Never share raw logs, tokens or private messages. Imported JSON is a replay, not independent proof that a run occurred.
- These are finite counterexamples. Passing does not establish exactly-once delivery under concurrency, crashes, unbounded lag or expiring keys.

## Add a counterexample

Can you make the total count look right while one request is duplicated and another disappears? [The test suite](tests/test_failures.py) has a two-request example. Contributions are welcome with a small synthetic trace, an expected outcome per intent, and a control run. [Suggest a case](https://github.com/kx-36/ackdrop/issues/new?template=counterexample.md).

```sh
python3 -m unittest discover -v
python3 -m web.build --check
python3 -m tools.build_zipapp dist/ackdrop.pyz
```

After changing a policy or the page, rebuild the standalone demo with `python3 -m web.build`. The optional LangGraph test is skipped if the library is absent. With Node installed, the suite also checks the browser validator against Python traces and deliberately inconsistent reports.

For a broader fault-injection environment see [Agent Fault Lab](https://github.com/vahapogut/agent-fault-lab). For real examples of the underlying design problem see [AgentScope Java #4612](https://github.com/agentscope-ai/agentscope-java/issues/4612) and [AgentProbe #222](https://github.com/chhayankjain/agentprobe-toolkit/issues/222). AckDrop is an independent teaching and testing project.

[MIT](LICENSE)
