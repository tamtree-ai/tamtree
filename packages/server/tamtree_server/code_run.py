"""In-editor Run Code helpers (CN3 / T1.4).

The shared, side-effect-free plumbing behind the studio `test-code` endpoint:
request/response shapes, log and error sanitization (MC-8), and Input Data
resolution. Credential material is **structurally** out of reach here (MC-3 /
ST-3): the Code node has no `credential` param, and the `{{ }}` scope built
below exposes only `$json` / `$node` — there is no credentials accessor to
resolve, so an Input Data expression can never surface a secret.

Keeping this out of `studio.py` lets the security tests exercise the sanitizers
and the resolver directly, not only through the HTTP endpoint.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel
from tamtree_engine.expressions import ExpressionError, ExpressionScope, resolve
from tamtree_sdk import Item

__all__ = [
    "CodeTestIn",
    "CodeTestOut",
    "resolve_inputs",
    "sanitize_error",
    "strip_control",
]

# ANSI escape sequences plus C0/C1 control characters. Logs are already split
# into lines, so nothing printable needs a control char — dropping them keeps a
# log line from moving the cursor, recolouring the terminal, or (with the UI
# rendering logs as text) smuggling anything active into the editor.
_CONTROL_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|[\x00-\x08\x0b-\x1f\x7f-\x9f]")

_MAX_ERROR_CHARS = 600


def strip_control(text: str) -> str:
    """MC-8: render captured output inert (drop ANSI escapes + control chars)."""
    return _CONTROL_RE.sub("", text)


def sanitize_error(message: str) -> str:
    """LL6: a plain, inert one-line error for the editor — control-stripped and
    length-capped. The runtime already returns a controlled message (no paths,
    no secrets); this is the last-mile guard before it reaches the browser."""
    cleaned = strip_control(message).strip()
    if len(cleaned) > _MAX_ERROR_CHARS:
        cleaned = cleaned[:_MAX_ERROR_CHARS] + "…"
    return cleaned or "code failed"


class CodeTestIn(BaseModel):
    code: str
    language: str = "python"
    input_data: list[dict[str, Any]] = []
    # When omitted the endpoint falls back to the node's pinned upstream output
    # (P3.4), else a single empty item.
    sample_items: list[dict[str, Any]] | None = None
    # D-CN8 egress. `allow_network` is the pre-T2.4 boolean, still accepted so an
    # editor tab left open across a deploy keeps working; `true` meant "reach
    # anything", which is `full`.
    network: str | None = None
    network_hosts: list[Any] = []
    allow_network: bool = False
    timeout_s: int = 30


class CodeTestOut(BaseModel):
    ok: bool
    items: list[dict[str, Any]] | None = None
    logs: list[str] | None = None
    error: str | None = None
    detail: str | None = None
    duration_ms: int = 0


def resolve_inputs(
    input_data: list[dict[str, Any]],
    *,
    sample_items: list[dict[str, Any]],
    node_items: dict[str, list[Item]],
) -> dict[str, Any]:
    """Resolve Input Data `{{ }}` values against the editor's sample scope and
    flatten them to the `inputs` dict the code sees — the same resolution and
    the same `build_inputs` validation a real run applies (`ctx.param`). Raises
    ValueError with a plain-language message on a bad expression or row."""
    first = sample_items[0] if sample_items else {"json": {}}
    scope = ExpressionScope(item=Item.model_validate(first), node_items=node_items)
    try:
        resolved = resolve(input_data, scope)
    except ExpressionError as error:
        raise ValueError(f"couldn't read your Input Data: {error}") from error
    # Call-time import (server → nodes is allowed by the layer contract; the
    # runtime image always ships tamtree-nodes — knowledge_ingest precedent).
    from tamtree_nodes.code import build_inputs

    return build_inputs(resolved)
