"""Step Workbench 1.4: the "Sent" record — what a step sent, redacted.

A node reports what it sent (or in a dry run would have sent) through
`ctx.report_sent`. Before the record is stored on the step row or returned by
the ephemeral Test step endpoint, it passes through `redact_sent` here: one
implementation, so the run drawer and the bench never disagree about what a
secret looks like.

Two rules, both applied everywhere in the record:

- **Credential values.** Every value of every credential the step read
  (`ctx.credential`, `ctx.refresh_credential`) is replaced wherever it
  appears, as a whole string or inside one: a bearer token in a header, an API
  key in a query string, a password in a connection URL.
- **Secret-shaped keys.** A mapping key that names a secret
  (`Authorization`, `Cookie`, `X-Api-Key`, `password`, …) has its value
  replaced whatever it is, because a step can also send a secret it did not
  get from a credential (one typed into a param).

Long strings are trimmed so a 20 MB upload body does not ride the step row.
"""

import re
from collections.abc import Collection, Mapping
from typing import Any

__all__ = ["REDACTED", "SENT_STRING_CAP", "is_secret_key", "redact_sent"]

REDACTED = "[redacted]"

#: Characters kept of any one string in a Sent record.
SENT_STRING_CAP = 32_000

#: Shorter values are not treated as secrets: replacing every "1" or "on" in a
#: request body would destroy the record and protect nothing.
_MIN_SECRET_LEN = 6

_SECRET_KEY = re.compile(
    r"^(authorization|proxy-authorization|cookie|set-cookie|x-api-key|api[-_]?key|"
    r"x-auth-token|x-access-token|access[-_]?token|refresh[-_]?token|client[-_]?secret|"
    r"password|passwd|secret|private[-_]?key|x-amz-security-token|x-goog-api-key|token)$",
    re.IGNORECASE,
)


def is_secret_key(key: str) -> bool:
    return bool(_SECRET_KEY.match(key.strip()))


def _cap(value: str) -> str:
    if len(value) <= SENT_STRING_CAP:
        return value
    return f"{value[:SENT_STRING_CAP]}…[{len(value) - SENT_STRING_CAP} more characters]"


def redact_sent(record: Mapping[str, Any], secrets: Collection[str] = ()) -> dict[str, Any]:
    """A copy of `record` with every secret replaced by `[redacted]`."""
    needles = sorted(
        {value for value in secrets if isinstance(value, str) and len(value) >= _MIN_SECRET_LEN},
        key=len,
        reverse=True,
    )

    def scrub(value: Any) -> Any:
        if isinstance(value, str):
            for needle in needles:
                if needle in value:
                    value = value.replace(needle, REDACTED)
            return _cap(value)
        if isinstance(value, Mapping):
            return {
                str(key): (REDACTED if is_secret_key(str(key)) and item else scrub(item))
                for key, item in value.items()
            }
        if isinstance(value, list | tuple):
            # A header list as pairs: `[["Authorization", "Bearer …"], …]`.
            if (
                len(value) == 2
                and isinstance(value[0], str)
                and is_secret_key(value[0])
                and value[1]
            ):
                return [value[0], REDACTED]
            return [scrub(item) for item in value]
        return value

    return scrub(dict(record))  # type: ignore[no-any-return]
