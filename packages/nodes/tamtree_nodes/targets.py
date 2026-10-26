"""Send plan S3: the few words that say what a live send reaches.

A node's `describe_target(params)` reads its stored params and says where a
live run goes — `"POST api.example.com"`, `"s3://media-bucket"` — for the
editor's run plan and send confirm. A param that is an expression is resolved
at run time, not here, so these helpers say less rather than guess.
"""

from typing import Any
from urllib.parse import urlparse

__all__ = ["s3_target", "target_host"]


def _literal(value: Any) -> str | None:
    """The param as plain text, or `None` when unset or an expression."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or "{{" in text or text.startswith("="):
        return None
    return text


def target_host(url: Any) -> str:
    """The host a URL param reaches; empty when it is unset or an expression."""
    text = _literal(url)
    if text is None:
        return ""
    parsed = urlparse(text if "://" in text else f"https://{text}")
    return parsed.hostname or ""


def s3_target(bucket: Any) -> str | None:
    """`s3://bucket`, or `None` when the bucket is unset or an expression."""
    name = _literal(bucket)
    return f"s3://{name}" if name else None
