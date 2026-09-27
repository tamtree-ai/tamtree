"""Shared `ToolRuntime` building blocks (P14 T7b).

These three helpers were born inside `code.py` for the `SubprocessToolRuntime`
and are now shared, unchanged in behaviour, with the curated-CLI runtime
(`curated.py`) so neither runtime has to import the other:

- `MissingRuntime` — the runtime binary for a tool isn't on this worker;
- `is_hosted_profile` — the SEC-D3 / TI-4 hosted-multitenant gate;
- `CtxBinaryStore` — the narrow bidirectional `BinaryStore` a node hands its
  runtime, built off the node's own `ExecutionContext`.

Keeping them here means the hosted gate and the binary handle have exactly one
definition, so a second runtime can never drift onto a weaker boundary — the
same rule that put the SEC-D1 sandbox in `sandbox.py` rather than in `code.py`.
"""

from __future__ import annotations

import os

# Re-exported under its historical name so `ffmpeg.py`, `curated.py` and their
# callers keep working. It moved out with the execution core (D16; now `tamtree_exec`, D17),
# because `deno_binary` raises it and now lives there — a second definition
# would mean a caller catching one and missing the other.
from tamtree_exec.code_execution import MissingRuntime
from tamtree_plugin_sdk import ExecutionContext
from tamtree_plugin_sdk.items import BinaryRef

__all__ = ["CtxBinaryStore", "MissingRuntime", "is_hosted_profile"]


#: SEC-D3 / TI-4. Mirrors `Settings.deployment_profile` rather than importing it:
#: the nodes package must not depend on the server package. Read per call, never
#: cached, so an operator changing the profile doesn't need a restart to be safe.
_DEPLOYMENT_PROFILE_ENV = "TAMTREE_DEPLOYMENT_PROFILE"


def is_hosted_profile() -> bool:
    """True on a hosted multi-tenant deployment, where the subprocess sandbox is
    not a strong enough boundary for customer code or attacker-controlled media
    (SEC-D3). The self-hosted default is the safe answer for an unset profile."""
    return os.environ.get(_DEPLOYMENT_PROFILE_ENV, "self_host").strip().lower() == "hosted"


class CtxBinaryStore:
    """Narrow bidirectional `BinaryStore` (P14 T7) a node hands its runtime — the
    workspace-bound `get_binary`/`put_binary` off the node's `ExecutionContext`,
    and nothing else. Built only when a step actually needs binary I/O, so an
    ordinary step never gets binary access."""

    def __init__(self, ctx: ExecutionContext) -> None:
        self._ctx = ctx

    async def put_binary(
        self, data: bytes, mime_type: str, file_name: str | None = None
    ) -> BinaryRef:
        return await self._ctx.put_binary(data, mime_type, file_name)

    async def get_binary(self, ref: BinaryRef) -> bytes:
        return await self._ctx.get_binary(ref)
