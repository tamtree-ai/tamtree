"""The stored shape of a switched-on built-in tool (crew-essentials CE4).

Only the ids and the `{id, allow_autonomous}` entry live here: the API reads
and writes them at boot, and the kernel boots with no plugin packages (§20.1).
What each tool *is* — its description, schema and policy flags — is
`tamtree_ai.builtin_tools.BUILTIN_TOOLS`, which must name exactly these ids.
"""

from typing import Final, Literal, get_args

from pydantic import BaseModel, ConfigDict

__all__ = ["BUILTIN_TOOL_IDS", "DEFAULT_BUILTIN_TOOLS", "BuiltinToolEntry", "BuiltinToolId"]

#: The ids as a type, so an unknown one is a plain validation error (a 422 at
#: the API) and the OpenAPI schema lists them.
BuiltinToolId = Literal["web_fetch", "http_request", "web_search", "current_datetime"]
BUILTIN_TOOL_IDS: Final[frozenset[str]] = frozenset(get_args(BuiltinToolId))

#: D5 (CE8): what a newly created agent starts with — the read-only pair, which
#: never needs approval. Existing agents are not backfilled.
DEFAULT_BUILTIN_TOOLS: Final[tuple[BuiltinToolId, ...]] = ("web_fetch", "current_datetime")


class BuiltinToolEntry(BaseModel):
    """One switched-on built-in, as stored. `allow_autonomous` is the same
    per-attachment opt-out of the approval gate a catalog tool carries."""

    model_config = ConfigDict(extra="forbid")

    id: BuiltinToolId
    allow_autonomous: bool = False
