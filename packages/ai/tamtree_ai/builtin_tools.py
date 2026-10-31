"""First-party built-in tools an agent or crew member switches on by id
(crew-essentials CE4).

A built-in is not a catalog row. Like the synthetic `knowledge_search`
attachment (`agentresolver._knowledge_tool_spec`), its `ToolSpec` is built at
graph-build time from what the version or member has switched on, so turning
one off takes effect on the next run with nothing to clean up. What is stored
is only `{id, allow_autonomous}` per enabled tool (`agent_versions.builtin_tools`,
or a member's `builtin_tools` param).

This module is the registry: the ids, what the model is told, and the policy
flags. The runtimes live server-side (`tamtree_server.builtin_tools`), keyed by
`entrypoint` in `native_runtimes`, because they need the egress-pinned HTTP
client and settings this package does not own.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict
from tamtree_plugin_sdk.tools import ToolSpec

__all__ = [
    "BUILTIN_TOOLS",
    "DEFAULT_BUILTIN_TOOLS",
    "BuiltinTool",
    "BuiltinToolEntry",
    "BuiltinToolId",
    "builtin_tool_specs",
    "with_builtin_tools",
]


@dataclass(frozen=True)
class BuiltinTool:
    """One built-in: its id (also the name the model calls it by, so it stays
    in the `[A-Za-z0-9_-]` alphabet every provider accepts), the native
    `entrypoint` its runtime is registered under, and its policy flags."""

    id: str
    entrypoint: str
    description: str
    input_schema: dict[str, Any]
    side_effecting: bool = False
    untrusted_source: bool = False


_URL = {"type": "string", "description": "The absolute http(s) URL."}

BUILTIN_TOOLS: dict[str, BuiltinTool] = {
    tool.id: tool
    for tool in (
        BuiltinTool(
            id="web_fetch",
            entrypoint="builtin.web_fetch",
            description=(
                "Fetch a web page with GET and return its readable text, with the"
                " page title and status. Use it to read a page you have a URL for."
            ),
            input_schema={
                "type": "object",
                "properties": {"url": _URL},
                "required": ["url"],
            },
            untrusted_source=True,
        ),
        BuiltinTool(
            id="http_request",
            entrypoint="builtin.http_request",
            description=(
                "Send an HTTP request (any method) and return the status, headers"
                " and body. It can change things outside Tamtree, so it may need"
                " approval. No stored credentials are attached."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "method": {
                        "type": "string",
                        "enum": ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"],
                    },
                    "url": _URL,
                    "headers": {"type": "object", "additionalProperties": {"type": "string"}},
                    "json": {"description": "A JSON body. Sets Content-Type for you."},
                    "body": {"type": "string", "description": "A raw text body."},
                },
                "required": ["method", "url"],
            },
            side_effecting=True,
            untrusted_source=True,
        ),
        BuiltinTool(
            id="web_search",
            entrypoint="builtin.web_search",
            description=(
                "Search the web and return the top results, each with a title, URL"
                " and snippet. Follow up with web_fetch to read a result in full."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for."},
                    "k": {"type": "integer", "description": "How many results. Defaults to 5."},
                },
                "required": ["query"],
            },
            untrusted_source=True,
        ),
        BuiltinTool(
            id="current_datetime",
            entrypoint="builtin.current_datetime",
            description=(
                "Return the current date and time, in UTC or in the IANA timezone"
                " you name (for example Europe/London)."
            ),
            input_schema={
                "type": "object",
                "properties": {"timezone": {"type": "string"}},
            },
        ),
    )
}

#: The ids as a type, so an unknown one is a plain validation error (a 422 at
#: the API) and the OpenAPI schema lists them. Kept equal to the registry.
BuiltinToolId = Literal["web_fetch", "http_request", "web_search", "current_datetime"]
assert set(get_args(BuiltinToolId)) == set(BUILTIN_TOOLS)

#: D5 (CE8): what a newly created agent starts with — the read-only pair.
DEFAULT_BUILTIN_TOOLS: tuple[str, ...] = ("web_fetch", "current_datetime")


class BuiltinToolEntry(BaseModel):
    """One switched-on built-in, as stored. `allow_autonomous` is the same
    per-attachment opt-out of the approval gate a catalog tool carries."""

    model_config = ConfigDict(extra="forbid")

    id: BuiltinToolId
    allow_autonomous: bool = False


def builtin_tool_specs(entries: list[BuiltinToolEntry]) -> list[ToolSpec]:
    """One native `ToolSpec` per switched-on built-in, in the given order; a
    repeated id binds once (binding a tool twice makes call routing ambiguous)."""
    specs: list[ToolSpec] = []
    seen: set[str] = set()
    for entry in entries:
        if entry.id in seen:
            continue
        seen.add(entry.id)
        tool = BUILTIN_TOOLS[entry.id]
        specs.append(
            ToolSpec(
                id=tool.id,
                kind="native",
                entrypoint=tool.entrypoint,
                side_effecting=tool.side_effecting,
                untrusted_source=tool.untrusted_source,
                allow_autonomous=entry.allow_autonomous,
                description=tool.description,
                input_schema=tool.input_schema,
            )
        )
    return specs


def with_builtin_tools(tools: list[ToolSpec], entries: list[BuiltinToolEntry]) -> list[ToolSpec]:
    """`tools` plus the built-ins' specs: the list the harness binds and gates.
    A built-in whose id a catalog spec already uses is skipped, never doubled."""
    taken = {spec.id for spec in tools}
    return [*tools, *(spec for spec in builtin_tool_specs(entries) if spec.id not in taken)]
