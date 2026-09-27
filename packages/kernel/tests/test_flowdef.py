"""§17.10 `FlowDefinition`/`NodeInstance` — schema-level round-trip coverage.

No dedicated suite existed for this module before W4 (node notes); this one
stays narrow to the note field's own contract rather than growing into a
general `FlowDefinition` test file.
"""

from tamtree_kernel import Connection, FlowDefinition, NodeInstance


def _flow(note: str | None) -> FlowDefinition:
    return FlowDefinition(
        flow_type="pipeline",
        nodes=[
            NodeInstance(id="trigger", type="test.trigger", position=(0.0, 0.0)),
            NodeInstance(id="route", type="test.if", position=(220.0, 0.0), note=note),
        ],
        connections=[Connection(from_node="trigger", to_node="route")],
        nodes_in_order=["trigger", "route"],
    )


def test_note_round_trips_through_save_and_load() -> None:
    """A saved draft is `model_dump_json()`'d into JSONB and `model_validate`'d
    back out on load (§17.10) — the exact round trip a note must survive."""
    original = _flow(note="ask finance before changing the threshold")
    reloaded = FlowDefinition.model_validate_json(original.model_dump_json())
    assert reloaded.nodes[1].note == "ask finance before changing the threshold"
    assert reloaded == original


def test_absent_note_defaults_to_none_not_a_required_field() -> None:
    """Stored drafts predate this field (§20.3 append-only-in-major): a
    `NodeInstance` with no `note` key at all must still validate."""
    node = NodeInstance.model_validate({"id": "a", "type": "test.set", "position": [0.0, 0.0]})
    assert node.note is None


def test_unset_note_round_trips_as_none() -> None:
    """The server's own save path (`studio.py`'s `PATCH /flows/{id}`) dumps
    with `model_dump(mode="json", by_alias=True)` — no `exclude_none` — so an
    unset note is stored as a literal `null`, not omitted. Round-trip it the
    same way and confirm it still comes back `None`, not the string `"null"`
    or an empty string."""
    flow = _flow(note=None)
    dumped = flow.model_dump(mode="json", by_alias=True)
    assert dumped["nodes"][1]["note"] is None
    reloaded = FlowDefinition.model_validate(dumped)
    assert reloaded.nodes[1].note is None
