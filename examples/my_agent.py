"""Replace this decision rule with your own trusted, offline code."""

from ackdrop import Intent, Mail


def act(intent: Intent, mail: Mail) -> str:
    # Keep the caller's request ID stable across retries, even on process restart.
    try:
        return mail.send(key=intent.id)
    except TimeoutError:
        return mail.lookup() or mail.send(key=intent.id)
