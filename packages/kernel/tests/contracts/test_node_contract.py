"""A minimal pass-through node through the §17.2/§17.3 Node contract base."""

from typing import ClassVar

import pytest
from tamtree_plugin_sdk import ExecutionContext, Item, Node, NodeManifest, PortSpec
from tamtree_plugin_sdk.testing import FakeExecutionContext, NodeContract


class EchoNode:
    manifest: ClassVar[NodeManifest] = NodeManifest(
        name="tamtree-kernel-tests.echo",
        display_name="Echo",
        description="Passes input items through unchanged",
        category="utility",
        kind="action",
        inputs=[PortSpec(name="main")],
        outputs=[PortSpec(name="main")],
        params=[],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": ctx.input_items()}


class TestEchoNodeContract(NodeContract):
    def make_node(self) -> EchoNode:
        return EchoNode()


async def test_fake_context_satisfies_execution_context_protocol() -> None:
    ctx = FakeExecutionContext()
    assert isinstance(ctx, ExecutionContext)
    ref = await ctx.put_binary(b"abc", "text/plain", file_name="a.txt")
    assert await ctx.get_binary(ref) == b"abc"
    assert ref.storage_key == "ws/ws_test/binary/bin_0"


def test_echo_node_satisfies_node_protocol() -> None:
    assert isinstance(EchoNode(), Node)


async def test_fake_context_searches_knowledge() -> None:
    """§17.3 P6.2: ranked chunks as plain dicts, `k`/`min_score` applied, and a
    KB that does not resolve raising rather than yielding nothing — a silent
    empty list would look exactly like a knowledge base with no matches."""
    ctx = FakeExecutionContext(
        chunks={
            "kb1": [
                {"id": "c1", "text": "alpha", "score": 0.9, "document_id": "d1", "ord": 0},
                {"id": "c2", "text": "beta", "score": 0.4, "document_id": "d1", "ord": 1},
            ],
            "kb_empty": [],
        }
    )
    hits = await ctx.knowledge_search("kb1", "what is alpha?")
    assert [hit["id"] for hit in hits] == ["c1", "c2"]
    assert set(hits[0]) == {"id", "text", "score", "document_id", "ord"}

    assert [hit["id"] for hit in await ctx.knowledge_search("kb1", "q", k=1)] == ["c1"]
    assert [hit["id"] for hit in await ctx.knowledge_search("kb1", "q", min_score=0.5)] == ["c1"]
    assert await ctx.knowledge_search("kb_empty", "q") == []  # no hits is not an error

    assert ctx.searches[0]["query"] == "what is alpha?"
    with pytest.raises(KeyError):
        await ctx.knowledge_search("gone", "q")


async def test_fake_context_runs_one_detector() -> None:
    """§17.3 WS4: one detector, one verdict dict — always the full shape, so a
    node reads `redacted_text` and `detector_error` without probing for keys.
    An unregistered name raises: a check that silently never runs is worse than
    a loud authoring error."""
    ctx = FakeExecutionContext(
        detectors={
            "pii": {"action": "redact", "detail": "email", "redacted_text": "[redacted]"},
            "flaky": {"action": "allow", "detector_error": True, "confidence": 0.0},
            "clean": {},
        }
    )
    verdict = await ctx.check("pii", "mail me at a@b.com")
    assert verdict == {
        "action": "redact",
        "detail": "email",
        "redacted_text": "[redacted]",
        "confidence": 1.0,
        "detector_error": False,
    }
    # Fail-open: a crashing detector is an allow that says so, never a block.
    assert await ctx.check("flaky", "hi") == {
        "action": "allow",
        "detail": None,
        "redacted_text": None,
        "confidence": 0.0,
        "detector_error": True,
    }
    assert (await ctx.check("clean", "hi"))["action"] == "allow"
    assert ctx.checks[0] == {"detector": "pii", "text": "mail me at a@b.com", "direction": "out"}

    with pytest.raises(ValueError, match="unknown detector 'nope'"):
        await ctx.check("nope", "hi")


async def test_fake_context_resolves_agents_and_skill_versions() -> None:
    """§17.3: the Agent step's two reads. `resolve_agent` yields None for an
    agent that is gone or unpublished; `skill_versions` yields the stored rows
    for the ids it knows, in the store's order — matching ids to rows and
    reading `scan_status` belong to the caller (SKILL.md is the AI layer's
    format, not this seam's)."""
    ctx = FakeExecutionContext(
        agents={"a1": {"instructions": "Summarize.", "skills": ["s2", "s1"], "tools": []}},
        skills={
            "s1": {"id": "s1", "name": "one", "content_md": "# one", "scan_status": "clean"},
            "s2": {"id": "s2", "name": "two", "content_md": "# two", "scan_status": "quarantined"},
        },
    )
    agent = await ctx.resolve_agent("a1")
    assert agent is not None and agent["instructions"] == "Summarize."
    assert await ctx.resolve_agent("gone") is None

    versions = await ctx.skill_versions(agent["skills"])
    assert [version["id"] for version in versions] == ["s1", "s2"]  # store order, not attach order
    assert [version["scan_status"] for version in versions] == ["clean", "quarantined"]
    assert await ctx.skill_versions(["unknown"]) == []
