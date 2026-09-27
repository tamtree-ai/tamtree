"""WS1 polling & ingress trigger nodes (P12 Triggers v1.1).

These are `kind="trigger"` nodes: activation registers them (a Temporal
Schedule for polling, per-kind ingress rows for the rest) and each fire
injects the fetched/received items as the node's "main" input — `execute`
passes them through, exactly like `WebhookTriggerNode`. The node carries only
config + credential *references* (I7 — no secret material); the worker
resolves and decrypts credentials at fire time.

Split out of `utility.py` (which was getting long); registered through the
same `tamtree.nodes` entry point via `UTILITY_NODES`.
"""

from typing import ClassVar

from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest

from tamtree_nodes.utility import _filter_param, _manifest, _payload_schema_param

__all__ = ["PollTriggerNode"]


class PollTriggerNode:
    """TR1 generic polling trigger: on a Temporal-Schedule interval the worker
    fetches `url`, extracts items via `items_path`, deduplicates them against a
    durable per-trigger cursor, and starts a run for the new items. Optional
    HTTP auth resolves from the §7 credential store (decrypted in the worker).
    `execute` passes the injected new items through (empty item on editor
    test-runs, like Manual)."""

    name: ClassVar[str] = "tamtree.poll_trigger"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.poll_trigger",
        display_name="Poll for new data",
        description="Checks an address on a schedule and starts the flow for anything new.",
        category="Triggers",
        kind="trigger",
        inputs=[],
        # Optional HTTP auth via the §7 store — the flow supplies the credential
        # id (type -> id), never an inline secret (I7). All three are optional;
        # the poll activity uses whichever one the flow supplies (at most one
        # kind of HTTP auth per poll). Covers token-in-header/query, HTTP basic,
        # and bearer feeds.
        credentials=[
            {"type": "api_key", "required": False},
            {"type": "basic_auth", "required": False},
            {"type": "bearer", "required": False},
        ],
        params=[
            {
                "name": "url",
                "label": "Address to check",
                "type": "string",
                "required": True,
                # The check happens outside any run — that is the whole point of
                # a poll — so there is no run data to reference. `items_path`
                # below is deliberately *not* flagged: it is read at the same
                # moment and is a real expression, because by then there is a
                # response to read.
                "literal_only": True,
                "description": "The HTTP address fetched on each check.",
            },
            {
                "name": "interval_minutes",
                "label": "How often to check (minutes)",
                "type": "number",
                "default": 5,
                "description": "Minutes between checks.",
            },
            {
                "name": "items_path",
                "label": "Where the items are",
                "type": "string",
                "description": (
                    "Expression selecting the list of items in the response, "
                    "e.g. {{ $json['items'] }}. Leave empty to treat the whole "
                    "response as one item (a top-level list becomes its elements)."
                ),
            },
            {
                "name": "dedupe_key",
                "label": "Unique field",
                "type": "string",
                "default": "id",
                # A field *name*, looked up with `item.get(...)` — not a path
                # and not an expression (`polling.py:_key`).
                "literal_only": True,
                "description": "The field on each item that says whether it has been seen before.",
            },
            {
                "name": "fire_mode",
                "label": "Start a run",
                "type": "options",
                "default": "batch",
                "options": [
                    {"value": "batch", "label": "Once for all new items"},
                    {"value": "per_item", "label": "Once per new item"},
                ],
            },
            {
                # TR10a: polling keeps overlap SKIP (a check that overruns the
                # next one must never double-fetch) and needs no catch-up — the
                # durable cursor means a missed check loses nothing, the next
                # one picks the items up. Jitter is the policy that does apply:
                # it spreads popular intervals across tenants (I1 fairness).
                "name": "jitter_seconds",
                "label": "Spread the check time (seconds)",
                "type": "number",
                "default": 0,
                "description": (
                    "Run each check at a random moment up to N seconds after it is "
                    "due, instead of exactly on the interval."
                ),
            },
            # A poll item is the feed entry itself, so its fields are top-level
            # — unlike the webhook's wrapped {'body': …} shape.
            _filter_param("{{ $json['status'] == 'open' }}"),
            _payload_schema_param(),
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": ctx.input_items() or [Item()]}
