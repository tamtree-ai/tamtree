"""Composer wave 1 — one turn end to end, on a FakeModel (no keys, no server).

What these pin: the event choreography of a turn (`flow_edit` per applied edit,
in order, then `composer_done`, then `run_complete`), that a rejected edit is
handed back to the model rather than ending the turn, and that the grounding
prompt says what the agent needs to be safe (catalog only, no credentials, no
JavaScript).
"""

from typing import Any, cast

from langchain_core.messages import AIMessage
from tamtree_ai.composer import ComposerDraft
from tamtree_ai.composer_prompt import (
    MAX_TRANSCRIPT_CHARS,
    MAX_TRANSCRIPT_TURNS,
    build_composer_messages,
    build_composer_prompt,
    catalog_line,
    render_manifest,
)
from tamtree_ai.composer_runner import (
    COMPOSER_INPUT_KEY,
    MAX_MODEL_CALLS,
    ComposerRunner,
)
from tamtree_ai.testing.composer_fixtures import catalog, empty_flow
from tamtree_ai.testing.fakes import FakeModel
from tamtree_sdk import FlowDefinition, NodeManifest, PluginRegistry
from tamtree_sdk.events import RunEvent, TokenEvent

WORKSPACE = "ws-1"
TURN = "turn-1"
HTTP = "tamtree-nodes.http"
CODE = "tamtree.code"
SLACK = "tamtree-nodes.slack"
PROFILE = {"name": "default", "provider": "fake", "model": "fake-1", "params": {}}


class MemoryObjectStore:
    def __init__(self) -> None:
        self.docs: dict[str, Any] = {}

    async def put_json(self, key: str, value: Any) -> None:
        self.docs[key] = value

    async def get_json(self, key: str) -> Any | None:
        return self.docs.get(key)

    async def put_bytes(self, key: str, data: bytes) -> None:  # pragma: no cover - unused
        raise NotImplementedError

    async def get_bytes(self, key: str) -> bytes | None:  # pragma: no cover - unused
        raise NotImplementedError


class FixedProfiles:
    def __init__(self, profile: dict[str, Any] | None = None) -> None:
        self.profile = profile
        self.asked: list[str | None] = []

    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        self.asked.append(name)
        return dict(self.profile) if self.profile else None

    async def resolve_route(
        self, workspace_id: str, *, tier: str | None = None, profile_name: str | None = None
    ) -> list[dict[str, Any]]:  # pragma: no cover - the composer resolves a profile, not a route
        return [dict(self.profile)] if self.profile else []

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        return None  # unpriced: turn cost stays 0


class StaticRegistry:
    """The one method the runner uses: `nodes()` → impls carrying manifests."""

    def __init__(self, manifests: dict[str, NodeManifest]) -> None:
        self._nodes = {name: _Impl(manifest) for name, manifest in manifests.items()}

    def nodes(self) -> dict[str, Any]:
        return dict(self._nodes)


class _Impl:
    def __init__(self, manifest: NodeManifest) -> None:
        self.manifest = manifest


class RecordingEvents:
    def __init__(self) -> None:
        self.lifecycle: list[RunEvent] = []
        self.tokens: list[TokenEvent] = []

    async def publish(self, event: RunEvent, *, workspace_id: str = WORKSPACE) -> str:
        self.lifecycle.append(event)
        return f"1-{len(self.lifecycle)}"

    async def publish_token(self, event: TokenEvent) -> None:
        self.tokens.append(event)

    def of(self, name: str) -> list[Any]:
        return [event for event in self.lifecycle if event.event == name]


def _noop_heartbeat() -> None:
    return None


def _call(name: str, args: dict[str, Any], index: int = 1) -> dict[str, Any]:
    return {"name": name, "args": args, "id": f"call-{name}-{index}"}


def _runner(
    model: FakeModel, document: dict[str, Any] | None = None
) -> tuple[ComposerRunner, RecordingEvents, MemoryObjectStore]:
    store = MemoryObjectStore()
    store.docs[COMPOSER_INPUT_KEY.format(workspace_id=WORKSPACE, turn_id=TURN)] = {
        "flow_type": "pipeline",
        "content": "build me something",
        "messages": [],
        **(document or {}),
    }
    events = RecordingEvents()
    runner = ComposerRunner(
        registry=cast(PluginRegistry, StaticRegistry(catalog())),
        models=cast(Any, FixedProfiles(PROFILE)),
        object_store=cast(Any, store),
        events=events,
        model_factory=lambda profile: model,
    )
    return runner, events, store


async def _run(runner: ComposerRunner) -> dict[str, Any]:
    return await runner.run_turn(
        {"workspace_id": WORKSPACE, "turn_id": TURN}, heartbeat=_noop_heartbeat
    )


# -- a whole turn ------------------------------------------------------------


async def test_a_scripted_turn_streams_its_edits_then_the_definition() -> None:
    model = FakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": HTTP, "params": {"url": "https://a"}})],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    _call(
                        "add_node",
                        {
                            "node_type": CODE,
                            "params": {"code": "items = items"},
                            "after_node_id": "http_1",
                        },
                    )
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": SLACK, "params": {"text": "hi"}})],
            ),
            AIMessage(
                content="",
                tool_calls=[_call("connect_nodes", {"from_node": "code_1", "to_node": "slack_1"})],
            ),
            AIMessage(content="Added the fetch, transform and Slack steps."),
        ]
    )
    runner, events, _ = _runner(model)

    result = await _run(runner)

    edits = events.of("flow_edit")
    assert [edit.op for edit in edits] == [
        "add_node",
        "add_node",
        "add_node",
        "add_connection",
    ]
    assert [edit.revision for edit in edits] == [1, 2, 3, 4]
    assert edits[0].summary == 'Added "HTTP Request" as http_1'

    done = events.of("composer_done")[0]
    assert done.status == "applied"
    assert done.revision == 4
    definition = FlowDefinition.model_validate(done.definition)
    assert [node.id for node in definition.nodes] == ["http_1", "code_1", "slack_1"]
    assert definition.nodes_in_order == ["http_1", "code_1", "slack_1"]

    assert events.lifecycle[-1].event == "run_complete"
    assert result["status"] == "applied"
    assert result["revision"] == 4


async def test_the_final_answer_streams_as_tokens() -> None:
    model = FakeModel(responses=[AIMessage(content="Nothing to change here.")])
    runner, events, _ = _runner(model)

    await _run(runner)

    assert "".join(token.delta for token in events.tokens) == "Nothing to change here."


async def test_a_turn_that_edits_nothing_reports_no_changes() -> None:
    model = FakeModel(responses=[AIMessage(content="I need more detail before I change anything.")])
    runner, events, _ = _runner(model)

    result = await _run(runner)

    done = events.of("composer_done")[0]
    assert done.status == "no_changes"
    assert done.definition is None
    assert result["status"] == "no_changes"
    assert events.lifecycle[-1].event == "run_complete"


async def test_a_rejected_edit_is_returned_to_the_model_which_self_corrects() -> None:
    model = FakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": "tamtree-nodes.slak"})],
            ),
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": SLACK, "params": {"text": "hi"}}, 2)],
            ),
            AIMessage(content="Added Slack."),
        ]
    )
    runner, events, _ = _runner(model)

    await _run(runner)

    # The rejected op never became an edit, and the model saw why.
    assert [edit.op for edit in events.of("flow_edit")] == ["add_node"]
    tool_results = [
        message
        for call in model.calls
        for message in call
        if getattr(message, "type", "") == "tool"
    ]
    assert any("unknown node type" in str(message.content) for message in tool_results)
    done = events.of("composer_done")[0]
    assert done.status == "applied"
    assert len(FlowDefinition.model_validate(done.definition).nodes) == 1


async def test_open_items_carry_what_the_user_still_has_to_do() -> None:
    model = FakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": SLACK, "params": {"text": "hi"}})],
            ),
            AIMessage(content="Added Slack — connect your account."),
        ]
    )
    runner, events, _ = _runner(model)

    result = await _run(runner)

    done = events.of("composer_done")[0]
    assert any("slack_api credential" in item for item in done.open_items)
    assert done.open_items == result["open_items"]


async def test_the_turn_starts_from_the_definition_in_the_input_document() -> None:
    existing = FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"id": "http_1", "type": HTTP, "params": {}, "position": [0, 0]}],
            "connections": [],
            "nodes_in_order": ["http_1"],
        }
    )
    model = FakeModel(
        responses=[
            AIMessage(content="", tool_calls=[_call("remove_node", {"node_id": "http_1"})]),
            AIMessage(content="Removed it."),
        ]
    )
    runner, events, _ = _runner(model, {"definition": existing.model_dump(mode="json")})

    await _run(runner)

    assert FlowDefinition.model_validate(events.of("composer_done")[0].definition).nodes == []


async def test_a_failing_model_closes_the_stream_instead_of_hanging() -> None:
    class BoomModel(FakeModel):
        def _next(self, messages: list[Any]) -> AIMessage:
            raise RuntimeError("provider exploded")

    runner, events, _ = _runner(BoomModel(responses=[AIMessage(content="never")]))

    result = await _run(runner)

    assert result["status"] == "failed"
    done = events.of("composer_done")[0]
    assert done.status == "failed" and done.definition is None
    assert events.lifecycle[-1].event == "run_failed"


async def test_the_step_limit_ends_the_turn_with_what_was_built() -> None:
    """A model that only ever calls tools would loop forever; the turn stops,
    keeps the edits, and tells the user to send another message."""
    looping = [
        AIMessage(
            content="",
            tool_calls=[_call("get_node_details", {"node_type": HTTP}, index)],
        )
        for index in range(MAX_MODEL_CALLS * 2 + 4)
    ]
    model = FakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[_call("add_node", {"node_type": HTTP, "params": {"url": "https://a"}})],
            ),
            *looping,
        ]
    )
    runner, events, _ = _runner(model)

    result = await _run(runner)

    done = events.of("composer_done")[0]
    assert done.status == "applied"
    assert any("step limit" in item for item in done.open_items)
    assert len(FlowDefinition.model_validate(done.definition).nodes) == 1
    assert events.lifecycle[-1].event == "run_complete"
    assert result["status"] == "applied"


async def test_flow_edit_detail_is_clipped() -> None:
    model = FakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    _call(
                        "add_node",
                        {"node_type": CODE, "params": {"code": "x = 1\n" * 400 + "items = [x]"}},
                    )
                ],
            ),
            AIMessage(content="done"),
        ]
    )
    runner, events, _ = _runner(model)

    await _run(runner)

    detail = events.of("flow_edit")[0].detail
    assert len(str(detail["params"])) <= 501


async def test_the_named_model_profile_is_the_one_resolved() -> None:
    profiles = FixedProfiles(PROFILE)
    store = MemoryObjectStore()
    store.docs[COMPOSER_INPUT_KEY.format(workspace_id=WORKSPACE, turn_id=TURN)] = {
        "flow_type": "pipeline",
        "content": "hi",
        "model_profile_name": "cheap",
    }
    runner = ComposerRunner(
        registry=cast(PluginRegistry, StaticRegistry(catalog())),
        models=cast(Any, profiles),
        object_store=cast(Any, store),
        events=RecordingEvents(),
        model_factory=lambda profile: FakeModel(responses=[AIMessage(content="ok")]),
    )

    await _run(runner)

    assert profiles.asked == ["cheap"]


# -- grounding ---------------------------------------------------------------


def _prompt(**kwargs: Any) -> str:
    draft = kwargs.pop("draft", None) or ComposerDraft(empty_flow(), catalog())
    return build_composer_prompt(draft=draft, manifests=catalog(), **kwargs)


def test_the_catalog_is_one_line_per_type_with_ports_and_param_names() -> None:
    line = catalog_line(catalog()[SLACK])

    assert line.startswith(f"{SLACK} — Slack (action/Communication):")
    assert "| in: main(main) | out: main(main) |" in line
    assert "params: channel, text" in line
    assert "\n" not in line


def test_every_non_abstract_type_appears_in_the_prompt_catalog() -> None:
    prompt = _prompt()

    for name in catalog():
        assert name in prompt


def test_types_already_in_the_flow_get_their_full_schema_inlined() -> None:
    draft = ComposerDraft(empty_flow(), catalog())
    draft.add_node(SLACK, {"text": "hi"})

    prompt = _prompt(draft=draft)

    assert "credentials: slack_api — the user connects these, you never fill them" in prompt
    assert "loads from the connected account" in prompt
    assert render_manifest(catalog()[HTTP]) not in prompt  # not in the flow: catalog line only


def test_the_prompt_states_the_rules_that_keep_the_composer_safe() -> None:
    prompt = _prompt()

    assert "Never fill in credentials" in prompt
    assert "{{ $json.field }}" in prompt
    assert "Python only" in prompt  # SEC-D1: no JavaScript bodies
    assert "container sandbox" in prompt
    assert "You do not run, save or publish anything" in prompt


def test_a_crew_prompt_adds_the_crew_rules() -> None:
    crew = ComposerDraft(empty_flow("crew"), catalog())

    assert "exactly one lead Agent" in _prompt(draft=crew)
    assert "exactly one lead Agent" not in _prompt()


def test_the_selected_node_section_names_it_and_its_neighbours() -> None:
    draft = ComposerDraft(empty_flow(), catalog())
    draft.add_node(HTTP, {"url": "https://a"})
    draft.add_node(CODE, {"code": "items = items"}, after_node_id="http_1")

    prompt = _prompt(draft=draft, selected_node_id="code_1")

    assert "The user has code_1 (tamtree.code) selected" in prompt
    assert "upstream: http_1" in prompt


def test_long_code_in_the_selected_node_is_capped() -> None:
    draft = ComposerDraft(empty_flow(), catalog())
    draft.add_node(CODE, {"code": "items = items\n" + "# pad\n" * 4000})

    prompt = _prompt(draft=draft, selected_node_id="code_1")

    assert "…" in prompt
    assert len(prompt) < 40_000


def test_workspace_context_lists_agents_profiles_and_flows() -> None:
    prompt = _prompt(
        agents=[{"id": "a1", "name": "Support", "instructions": "Answer tickets. Politely."}],
        model_profiles=[{"name": "default", "provider": "anthropic", "model": "claude"}],
        flows=[{"id": "f1", "name": "Nightly", "flow_type": "pipeline"}],
    )

    assert "a1 — Support: Answer tickets." in prompt
    assert "default (anthropic/claude)" in prompt
    assert "f1 — Nightly (pipeline)" in prompt


def test_the_transcript_keeps_the_most_recent_turns() -> None:
    transcript = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": f"m{index}"}
        for index in range(MAX_TRANSCRIPT_TURNS + 6)
    ]

    messages = build_composer_messages(transcript, "and now this")

    assert len(messages) == MAX_TRANSCRIPT_TURNS + 1
    assert messages[0]["content"] == "m6"  # the oldest turns were dropped
    assert messages[-1] == {"role": "user", "content": "and now this"}


def test_a_huge_transcript_is_capped_by_characters_too() -> None:
    transcript = [{"role": "user", "content": "x" * 20_000} for _ in range(5)]

    messages = build_composer_messages(transcript, "now this")

    assert sum(len(message["content"]) for message in messages) <= MAX_TRANSCRIPT_CHARS + 8


def test_grounding_size_is_recorded_for_the_checkpoint() -> None:
    """CP-C1 asks for a measurement, so it is asserted rather than eyeballed:
    the fixture catalog's grounding must stay far under the ~8k-token target
    (≈4 chars/token). The real catalog is larger, but the shape — one line per
    type, schemas on demand — is what the bound rests on."""
    prompt = _prompt()

    assert len(prompt) // 4 < 8_000
