"""Standard Webhooks signing and verification (§17.13).

Every request the Cloud Function node sends to an HTTPS function, and every
callback it accepts, is signed the way the Standard Webhooks spec says
(standardwebhooks.com), so a function verifies with an off-the-shelf library
in any language rather than with something Tamtree invented:

- headers `webhook-id`, `webhook-timestamp` (unix seconds) and
  `webhook-signature` — a space-separated list of `v1,<base64>` entries, so a
  secret can rotate without a window where one side refuses the other;
- HMAC-SHA256 over `{id}.{timestamp}.{body}`, keyed by the base64 bytes after
  the `whsec_` prefix;
- a timestamp tolerance (5 minutes by default) against replay.

Pure functions over bytes: no HTTP, no clock unless one is passed in. The run
callbacks Tamtree already sends keep their own `X-Tamtree-Signature`; this
module is for the new surfaces only.
"""

import base64
import hashlib
import hmac
import secrets
import time
from collections.abc import Mapping
from typing import Final

__all__ = [
    "SECRET_PREFIX",
    "WebhookVerificationError",
    "generate_secret",
    "sign",
    "signed_headers",
    "verify",
]

SECRET_PREFIX: Final = "whsec_"
DEFAULT_TOLERANCE_S: Final = 300


class WebhookVerificationError(Exception):
    """The request is not what its headers claim. The message never includes
    the secret, the expected signature, or the body."""


def generate_secret() -> str:
    """A fresh `whsec_` secret: 32 random bytes, base64."""
    return SECRET_PREFIX + base64.b64encode(secrets.token_bytes(32)).decode()


def _key(secret: str) -> bytes:
    raw = secret.removeprefix(SECRET_PREFIX)
    try:
        return base64.b64decode(raw, validate=True)
    except ValueError as error:
        raise ValueError("a Standard Webhooks secret is `whsec_` + base64") from error


def sign(secret: str, *, msg_id: str, timestamp: int, body: bytes) -> str:
    """One `v1,<base64>` signature entry."""
    signed = f"{msg_id}.{timestamp}.".encode() + body
    digest = hmac.new(_key(secret), signed, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def signed_headers(
    secret: str, *, msg_id: str, body: bytes, timestamp: int | None = None
) -> dict[str, str]:
    """The three headers for one outbound request."""
    ts = int(time.time()) if timestamp is None else timestamp
    return {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": sign(secret, msg_id=msg_id, timestamp=ts, body=body),
    }


def verify(
    secret: str,
    headers: Mapping[str, str],
    body: bytes,
    *,
    tolerance_s: int = DEFAULT_TOLERANCE_S,
    now: int | None = None,
) -> str:
    """Check one inbound request; return its `webhook-id` on success.

    Header names are matched case-insensitively. Any one `v1` entry matching is
    enough (that is what makes rotation seamless); every comparison is
    constant-time.
    """
    lowered = {name.lower(): value for name, value in headers.items()}
    msg_id = lowered.get("webhook-id")
    stamp = lowered.get("webhook-timestamp")
    signatures = lowered.get("webhook-signature")
    if not msg_id or not stamp or not signatures:
        raise WebhookVerificationError("missing Standard Webhooks headers")
    try:
        timestamp = int(stamp)
    except ValueError as error:
        raise WebhookVerificationError("webhook-timestamp is not a unix time") from error
    current = int(time.time()) if now is None else now
    if abs(current - timestamp) > tolerance_s:
        raise WebhookVerificationError("webhook-timestamp is outside the tolerance")
    expected = sign(secret, msg_id=msg_id, timestamp=timestamp, body=body)
    for entry in signatures.split():
        if entry.startswith("v1,") and hmac.compare_digest(entry, expected):
            return msg_id
    raise WebhookVerificationError("no webhook-signature entry matches")
