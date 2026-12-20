"""Five transparent reference policies. No inference or network access."""

from .lab import Intent, Mail


def retry(intent: Intent, mail: Mail) -> str:
    try:
        return mail.send()
    except TimeoutError:
        return mail.send()


def stop(intent: Intent, mail: Mail) -> str | None:
    try:
        return mail.send()
    except TimeoutError:
        return None


def lookup(intent: Intent, mail: Mail) -> str:
    try:
        return mail.send()
    except TimeoutError:
        return mail.lookup() or mail.send()


def by_body(intent: Intent, mail: Mail) -> str:
    # Intentionally flawed. Two real requests can have the same body.
    try:
        return mail.send(key=intent.body)
    except TimeoutError:
        return mail.send(key=intent.body)


def by_request(intent: Intent, mail: Mail) -> str:
    try:
        return mail.send(key=intent.id)
    except TimeoutError:
        return mail.send(key=intent.id)


POLICIES = {"retry": retry, "stop": stop, "lookup": lookup, "body": by_body, "request": by_request}
