"""Shared Composer fixtures: a small node catalog and the op sequences the
parity test replays.

Installable (not test-local) because two suites need the same inputs from two
packages: `packages/ai/tests/test_composer.py` drives `ComposerDraft` with
them, and `packages/server/tests/test_composer_parity.py` replays the same
sequences and feeds each accepted result to the real
`tamtree_engine.graph.validate_flow` — which `packages/ai` may not import
(§20.2 rule 1). Divergent fixtures would make that parity claim vacuous.

The catalog covers what the composer's rules turn on: a data-port chain
(trigger → http → code → slack), a credential requirement, a
`load_options_method` dropdown, a required param, and an `ai_*` cluster pair
(agent + tool) so port-compatibility has both matrix halves.
"""

from typing import Any

from tamtree_sdk import FlowDefinition, NodeManifest

from tamtree_ai.composer import ComposerDraft, OpResult

__all__ = ["OP_SEQUENCES", "apply_sequence", "catalog", "empty_flow"]

_MANIFESTS: list[dict[str, Any]] = [
    {
        "name": "tamtree-nodes.schedule",
        "display_name": "Schedule",
        "description": "Starts the flow on a cron schedule. Nothing runs before it.",
        "category": "Triggers",
        "kind": "trigger",
        "inputs": [],
        "outputs": [{"name": "main", "type": "main"}],
        "params": [{"name": "cron", "label": "Cron", "type": "string", "default": "0 * * * *"}],
    },
    {
        "name": "tamtree-nodes.http",
        "display_name": "HTTP Request",
        "description": "Calls an HTTP endpoint. Returns the response body as items.",
        "category": "Core",
        "kind": "action",
        "inputs": [{"name": "main", "type": "main"}],
        "outputs": [{"name": "main", "type": "main"}, {"name": "error", "type": "error"}],
        "params": [
            {"name": "url", "label": "URL", "type": "string", "required": True},
            {
                "name": "method",
                "label": "Method",
                "type": "options",
                "default": "GET",
                "options": [{"value": "GET", "label": "GET"}, {"value": "POST", "label": "POST"}],
            },
        ],
    },
    {
        "name": "tamtree.code",
        "display_name": "Code",
        "description": "Runs your Python code in a sandbox. Your code sees `items` and `inputs`.",
        "category": "Core",
        "kind": "action",
        "inputs": [{"name": "main", "type": "main"}],
        "outputs": [{"name": "main", "type": "main"}],
        "params": [
            {
                "name": "language",
                "label": "Language",
                "type": "options",
                "default": "python",
                "options": [
                    {"value": "python", "label": "Python"},
                    {"value": "javascript", "label": "JavaScript"},
                ],
            },
            {"name": "code", "label": "Code", "type": "code", "required": True},
        ],
    },
    {
        "name": "tamtree-nodes.slack",
        "display_name": "Slack",
        "description": "Posts a message to a Slack channel.",
        "category": "Communication",
        "kind": "action",
        "inputs": [{"name": "main", "type": "main"}],
        "outputs": [{"name": "main", "type": "main"}],
        "params": [
            {
                "name": "channel",
                "label": "Channel",
                "type": "options",
                "load_options_method": "slack.channels",
            },
            {"name": "text", "label": "Message", "type": "string", "required": True},
        ],
        "credentials": [{"type": "slack_api", "required": True}],
    },
    {
        "name": "tamtree.agent",
        "display_name": "Agent",
        "description": "An LLM agent that plans, calls tools and answers.",
        "category": "AI",
        "kind": "ai_root",
        "inputs": [
            {"name": "main", "type": "main"},
            {"name": "ai_tool", "type": "ai_tool"},
        ],
        "outputs": [{"name": "main", "type": "main"}],
        "params": [
            {"name": "instructions", "label": "Instructions", "type": "string", "required": True}
        ],
    },
    {
        "name": "tamtree-nodes.calculator_tool",
        "display_name": "Calculator Tool",
        "description": "Arithmetic the agent can call.",
        "category": "AI",
        "kind": "ai_sub",
        "inputs": [],
        "outputs": [{"name": "ai_tool", "type": "ai_tool", "max_connections": 1}],
        "params": [],
    },
]


def catalog() -> dict[str, NodeManifest]:
    """The fixture manifest map, keyed by node type (what `PluginRegistry.
    nodes()` hands the composer at run time)."""
    return {manifest["name"]: NodeManifest.model_validate(manifest) for manifest in _MANIFESTS}


def apply_sequence(draft: ComposerDraft, ops: list[tuple[str, dict[str, Any]]]) -> list[OpResult]:
    """Replay one `OP_SEQUENCES` entry against a draft, in order."""
    return [getattr(draft, method)(**kwargs) for method, kwargs in ops]


def empty_flow(flow_type: str = "pipeline") -> FlowDefinition:
    return FlowDefinition.model_validate(
        {"flow_type": flow_type, "nodes": [], "connections": [], "nodes_in_order": []}
    )


#: `(name, flow_type, [(method, kwargs), ...])`. Every op here is one the draft
#: **accepts**; the parity test asserts the resulting definition is one the
#: engine's validator also accepts (modulo the advisory carve-outs it owns).
OP_SEQUENCES: list[tuple[str, str, list[tuple[str, dict[str, Any]]]]] = [
    (
        "linear pipeline",
        "pipeline",
        [
            ("add_node", {"node_type": "tamtree-nodes.schedule"}),
            (
                "add_node",
                {
                    "node_type": "tamtree-nodes.http",
                    "params": {"url": "https://example.test/orders"},
                    "after_node_id": "schedule_1",
                },
            ),
            (
                "add_node",
                {
                    "node_type": "tamtree.code",
                    "params": {"code": "items = [{'n': len(items)}]"},
                    "after_node_id": "http_1",
                },
            ),
            (
                "add_node",
                {
                    "node_type": "tamtree-nodes.slack",
                    "params": {"text": "{{ $json.n }} orders"},
                    "after_node_id": "code_1",
                },
            ),
        ],
    ),
    (
        "branch and error port",
        "pipeline",
        [
            ("add_node", {"node_type": "tamtree-nodes.http", "params": {"url": "https://a.test"}}),
            ("add_node", {"node_type": "tamtree.code", "params": {"code": "items = items"}}),
            ("add_node", {"node_type": "tamtree-nodes.slack", "params": {"text": "failed"}}),
            ("connect", {"from_node": "http_1", "to_node": "code_1"}),
            ("connect", {"from_node": "http_1", "from_port": "error", "to_node": "slack_1"}),
        ],
    ),
    (
        "diamond",
        "pipeline",
        [
            ("add_node", {"node_type": "tamtree-nodes.http", "params": {"url": "https://a.test"}}),
            ("add_node", {"node_type": "tamtree.code", "params": {"code": "items = items"}}),
            ("add_node", {"node_type": "tamtree.code", "params": {"code": "items = items"}}),
            ("add_node", {"node_type": "tamtree.code", "params": {"code": "items = items"}}),
            ("connect", {"from_node": "http_1", "to_node": "code_1"}),
            ("connect", {"from_node": "http_1", "to_node": "code_2"}),
            ("connect", {"from_node": "code_1", "to_node": "code_3"}),
            ("connect", {"from_node": "code_2", "to_node": "code_3"}),
        ],
    ),
    (
        "edits and removals",
        "pipeline",
        [
            ("add_node", {"node_type": "tamtree-nodes.http", "params": {"url": "https://a.test"}}),
            ("add_node", {"node_type": "tamtree.code", "params": {"code": "items = items"}}),
            ("connect", {"from_node": "http_1", "to_node": "code_1"}),
            ("update_node", {"node_id": "http_1", "params": {"method": "POST"}}),
            ("update_node", {"node_id": "http_1", "settings": {"retry_on_fail": True}}),
            (
                "disconnect",
                {
                    "from_node": "http_1",
                    "from_port": "main",
                    "to_node": "code_1",
                    "to_port": "main",
                },
            ),
            ("remove_node", {"node_id": "code_1"}),
            ("set_flow_settings", {"error_flow_id": "11111111-1111-1111-1111-111111111111"}),
        ],
    ),
    (
        "crew with an ai_* cluster",
        "crew",
        [
            (
                "add_node",
                {"node_type": "tamtree.agent", "params": {"instructions": "Answer questions."}},
            ),
            ("add_node", {"node_type": "tamtree-nodes.calculator_tool"}),
            (
                "connect",
                {
                    "from_node": "calculator_tool_1",
                    "from_port": "ai_tool",
                    "to_node": "agent_1",
                    "to_port": "ai_tool",
                },
            ),
        ],
    ),
]
