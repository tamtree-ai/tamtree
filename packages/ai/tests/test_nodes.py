"""P4.2: the AI nodes — LLM Chat streaming `TokenEvent`s through the
context, deterministic fake embeddings, and Classify/Extract structured
output with exactly one schema-validation retry. Router calls run through
the real LiteLLM Router with the fake provider's `mock_response` (scriptable
via profile params since P4.2); the retry counting uses a stub router."""

import json
import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from tamtree_ai import nodes as ai_nodes
from tamtree_ai.embeddings import fake_embedding
from tamtree_ai.models import FAKE_RESPONSE
from tamtree_ai.nodes import (
    AI_NODES,
    AgentNode,
    ClassifyNode,
    EmbedNode,
    ExtractNode,
    LlmChatNode,
)
from tamtree_sdk.events import TokenEvent
from tamtree_sdk.testing import FakeExecutionContext


def _fake_profile(
    name: str = "fake default", *, is_default: bool = True, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    # A distinct id per name so the node's per-profile `_RouterCache` (keyed by
    # id) builds one router per cascade candidate (P6.6).
    ident = str(uuid.uuid5(uuid.NAMESPACE_OID, name))
    return {
        "id": ident,
        "name": name,
        "provider": "fake",
        "model": "fakemodel",
        "params": params or {},
        "api_key": None,
        "is_default": is_default,
    }


def _ctx(
    params: dict[str, Any],
    profile: dict[str, Any] | None = None,
) -> FakeExecutionContext:
    profile = profile or _fake_profile()
    return FakeExecutionContext(params=params, model_profiles={profile["name"]: profile})


# -- manifests ----------------------------------------------------------------


def test_ai_nodes_are_ai_root_single_call_nodes() -> None:
    assert [node.manifest.name for node in AI_NODES] == [
        "tamtree.agent",
        "tamtree.llm_chat",
        "tamtree.embed",
        "tamtree.classify",
        "tamtree.extract",
    ]
    for node in AI_NODES:
        assert node.manifest.kind == "ai_root"  # routes to run_agent_step (§6.5)
        assert node.manifest.category == "AI"


def test_agent_manifest_matches_crew_config_and_spec() -> None:
    manifest = AgentNode.manifest
    param_names = [field.name for field in manifest.params]
    # P-AGENTS: the lead's config lives on the referenced agent (agent_id);
    # only crew composition (members) + loop knobs stay on the node.
    assert param_names == [
        "agent_id",
        "members",
        "max_iterations",
        "segment_max_turns",
        "human_input_timeout_s",
        "timeout_default",
    ]
    defaults = {field.name: field.default for field in manifest.params}
    assert defaults["members"] == []
    assert defaults["max_iterations"] == 40
    assert defaults["segment_max_turns"] == 10
    assert defaults["human_input_timeout_s"] == 86_400.0
    assert defaults["timeout_default"] == (
        "No human reply arrived in time; continue with your best judgment."
    )
    # The lead's attachments live on the referenced agent, not on canvas ports.
    assert [port.name for port in manifest.inputs] == ["main"]


async def test_agent_execute_raises_not_implemented() -> None:
    """Defense in depth behind the plan-time refusal, and the same plain-language
    copy: the author reads it in the editor lint, the run error, or (never, in
    practice) here."""
    with pytest.raises(NotImplementedError, match="only runs inside a crew workflow"):
        await AgentNode().execute(FakeExecutionContext(params={}))


# -- LLM Chat -------------------------------------------------------------------


async def test_llm_chat_streams_tokens_and_outputs_text() -> None:
    ctx = _ctx({"prompt": "ping", "system_prompt": "be terse"})
    outputs = await LlmChatNode().execute(ctx)

    [item] = outputs["main"]
    assert item.json_["text"] == FAKE_RESPONSE
    assert item.json_["model_profile"] == "fake default"

    tokens = [event for event in ctx.events if isinstance(event, TokenEvent)]
    assert tokens, "chat must stream TokenEvents while executing"
    assert "".join(token.delta for token in tokens) == FAKE_RESPONSE
    assert all(token.step_id == ctx.node_id for token in tokens)


async def test_llm_chat_named_profile_and_missing_profile() -> None:
    named = _fake_profile("scripted", is_default=False)
    ctx = FakeExecutionContext(
        params={"prompt": "ping", "model_profile": "scripted"},
        model_profiles={"scripted": named},
    )
    outputs = await LlmChatNode().execute(ctx)
    assert outputs["main"][0].json_["model_profile"] == "scripted"

    with pytest.raises(KeyError):
        # No default profile configured and no name given.
        await LlmChatNode().execute(FakeExecutionContext(params={"prompt": "ping"}))


async def test_llm_chat_requires_a_prompt() -> None:
    with pytest.raises(ValueError, match="prompt"):
        await LlmChatNode().execute(_ctx({"prompt": ""}))


# -- Embed ----------------------------------------------------------------------


async def test_embed_fake_provider_is_deterministic() -> None:
    outputs = await EmbedNode().execute(_ctx({"text": "hello world"}))
    [item] = outputs["main"]
    assert item.json_["dims"] == ai_nodes.FAKE_EMBED_DIMS
    assert item.json_["embedding"] == fake_embedding("hello world")
    assert all(-1.0 <= value <= 1.0 for value in item.json_["embedding"])
    assert fake_embedding("hello world") != fake_embedding("goodbye world")


# -- Classify / Extract -----------------------------------------------------------


async def test_classify_picks_a_category() -> None:
    profile = _fake_profile(params={"mock_response": '{"category": "billing"}'})
    ctx = _ctx({"text": "refund my card", "categories": ["billing", "support"]}, profile)
    outputs = await ClassifyNode().execute(ctx)
    assert outputs["main"][0].json_["category"] == "billing"


async def test_classify_rejects_bad_categories() -> None:
    with pytest.raises(ValueError, match="categories"):
        await ClassifyNode().execute(_ctx({"text": "x", "categories": []}))


async def test_extract_parses_fenced_json() -> None:
    profile = _fake_profile(params={"mock_response": '```json\n{"name": "Ada"}\n```'})
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }
    ctx = _ctx({"text": "Ada wrote the notes", "schema": schema}, profile)
    outputs = await ExtractNode().execute(ctx)
    assert outputs["main"][0].json_["data"] == {"name": "Ada"}


async def test_extract_rejects_a_non_schema() -> None:
    with pytest.raises(ValueError, match="schema"):
        await ExtractNode().execute(_ctx({"text": "x", "schema": {}}))


# -- schema-validation retry x1 (WS4 `schema` row) ---------------------------------


class _ScriptedRouter:
    """Stands in for the LiteLLM Router: returns scripted replies in order
    and counts calls, so the retry contract is assertable."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.calls = 0
        self.messages_seen: list[list[dict[str, str]]] = []

    async def acompletion(self, **kwargs: Any) -> Any:
        self.messages_seen.append(list(kwargs["messages"]))
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> Any:
    def _install(replies: list[str]) -> _ScriptedRouter:
        router = _ScriptedRouter(replies)
        monkeypatch.setattr(ai_nodes, "build_router", lambda profiles: router)
        return router

    return _install


async def test_invalid_output_retries_once_with_feedback(scripted: Any) -> None:
    router = scripted(['{"category": "nope"}', '{"category": "billing"}'])
    ctx = _ctx({"text": "refund", "categories": ["billing", "support"]})
    outputs = await ClassifyNode().execute(ctx)
    assert outputs["main"][0].json_["category"] == "billing"
    assert router.calls == 2
    # The retry turn carries the failed reply + the validation error back.
    retry_messages = router.messages_seen[1]
    assert retry_messages[-2]["role"] == "assistant"
    assert retry_messages[-2]["content"] == '{"category": "nope"}'
    assert "invalid" in retry_messages[-1]["content"]


async def test_still_invalid_after_retry_fails_the_step(scripted: Any) -> None:
    router = scripted(["not json at all"])
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }
    with pytest.raises(ValueError, match="after one retry"):
        await ExtractNode().execute(_ctx({"text": "x", "schema": schema}))
    assert router.calls == 2  # exactly one retry, then fail


async def test_valid_json_wrong_schema_counts_as_invalid(scripted: Any) -> None:
    router = scripted([json.dumps({"name": 42})])
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }
    with pytest.raises(ValueError, match="after one retry"):
        await ExtractNode().execute(_ctx({"text": "x", "schema": schema}))
    assert router.calls == 2


# -- LL1: streamed token-usage capture (LLM Chat node) -----------------------


async def test_llm_chat_captures_usage_from_final_empty_choices_frame(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The LLM-Chat node requests the final usage frame (`include_usage`) and
    records the tokens it carries — the OpenAI-style streamed-spend path."""

    class _UsageTailRouter:
        async def acompletion(self, **kwargs: Any) -> Any:
            assert kwargs.get("stream_options") == {"include_usage": True}

            async def gen() -> Any:
                yield SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content="hi"))], usage=None
                )
                yield SimpleNamespace(
                    choices=[], usage=SimpleNamespace(prompt_tokens=9, completion_tokens=4)
                )

            return gen()

    monkeypatch.setattr(ai_nodes, "build_router", lambda profiles: _UsageTailRouter())
    outputs = await LlmChatNode().execute(_ctx({"prompt": "ping"}))
    assert outputs["main"][0].json_["text"] == "hi"
    assert outputs["main"][0].json_["usage"] == {"tokens_in": 9, "tokens_out": 4}


# -- P6.6 routing & cascades -------------------------------------------------


class _StreamRouter:
    """A Router whose `acompletion(stream=True)` either raises (a provider
    failure) or yields one scripted content chunk."""

    def __init__(self, *, fail: bool = False, text: str = "") -> None:
        self.fail = fail
        self.text = text
        self.calls = 0

    async def acompletion(self, **kwargs: Any) -> Any:
        self.calls += 1
        if self.fail:
            raise RuntimeError("provider down")

        async def gen() -> Any:
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content=self.text))],
                usage=SimpleNamespace(prompt_tokens=3, completion_tokens=2),
            )

        return gen()


def _by_profile(monkeypatch: pytest.MonkeyPatch, routers: dict[str, Any]) -> None:
    """Route `build_router([profile])` to the stub keyed by the profile name,
    so a cascade over two profiles gets two distinct scripted routers."""
    monkeypatch.setattr(ai_nodes, "build_router", lambda profiles: routers[profiles[0].name])


def _route_ctx(params: dict[str, Any]) -> FakeExecutionContext:
    profiles = {
        "cheap": _fake_profile("cheap", is_default=False),
        "smart": _fake_profile("smart", is_default=False),
    }
    return FakeExecutionContext(
        params={**params, "model_tier": "balanced"},
        model_profiles=profiles,
        routing_rules={"balanced": ["cheap", "smart"]},
    )


async def test_classify_cascades_to_next_profile_on_schema_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    routers = {
        "cheap": _ScriptedRouter(["not json"]),  # invalid on both the call + retry
        "smart": _ScriptedRouter(['{"category": "billing"}']),
    }
    _by_profile(monkeypatch, routers)
    ctx = _route_ctx({"text": "refund", "categories": ["billing", "support"]})
    outputs = await ClassifyNode().execute(ctx)
    assert outputs["main"][0].json_["category"] == "billing"
    assert outputs["main"][0].json_["model_profile"] == "smart"  # failed over
    assert routers["cheap"].calls == 2  # first call + one retry, both invalid
    assert routers["smart"].calls == 1


async def test_structured_cascade_exhausted_raises_last_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    routers = {"cheap": _ScriptedRouter(["not json"]), "smart": _ScriptedRouter(["also bad"])}
    _by_profile(monkeypatch, routers)
    schema = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
    with pytest.raises(ValueError, match="after one retry"):
        await ExtractNode().execute(_route_ctx({"text": "x", "schema": schema}))
    assert routers["cheap"].calls == 2
    assert routers["smart"].calls == 2  # both candidates tried, then the last error surfaced


async def test_llm_chat_fails_over_before_first_token(monkeypatch: pytest.MonkeyPatch) -> None:
    routers = {"cheap": _StreamRouter(fail=True), "smart": _StreamRouter(text="hello")}
    _by_profile(monkeypatch, routers)
    outputs = await LlmChatNode().execute(_route_ctx({"prompt": "hi"}))
    assert outputs["main"][0].json_["text"] == "hello"
    assert outputs["main"][0].json_["model_profile"] == "smart"
    assert routers["cheap"].calls == 1
    assert routers["smart"].calls == 1


async def test_llm_chat_pinned_profile_does_not_route(monkeypatch: pytest.MonkeyPatch) -> None:
    # An explicit model_profile wins over the tier — no cascade, "cheap" unused.
    routers = {"cheap": _StreamRouter(fail=True), "smart": _StreamRouter(text="pinned")}
    _by_profile(monkeypatch, routers)
    ctx = _route_ctx({"prompt": "hi", "model_profile": "smart"})
    outputs = await LlmChatNode().execute(ctx)
    assert outputs["main"][0].json_["model_profile"] == "smart"
    assert routers["cheap"].calls == 0
