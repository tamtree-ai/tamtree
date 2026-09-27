"""Phase 1 acceptance: the data-shaping nodes (Split Out, Aggregate, Sort).

`ctx.param` returns `None` for a param a flow never set (the engine resolves
against the stored params, not the manifest defaults), so every test that
cares about a default leaves the param out rather than restating it.
"""

from typing import Any

import pytest
from tamtree_nodes import AggregateNode, SetVariableNode, SortNode, SplitOutNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item


def _items(*jsons: dict[str, Any]) -> list[Item]:
    return [Item.model_validate({"json": json}) for json in jsons]


def _jsons(items: list[Item]) -> list[dict[str, Any]]:
    return [item.json_ for item in items]


# -- Split Out -----------------------------------------------------------------


async def test_split_out_fans_an_object_list_into_items() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"results": [{"id": 1}, {"id": 2}], "page": 7})},
        params={"field": "results"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"id": 1}, {"id": 2}]


async def test_split_out_carries_other_fields_when_asked() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"results": [{"id": 1}], "page": 7})},
        params={"field": "results", "include": "all_other_fields"},
    )
    outputs = await SplitOutNode().execute(ctx)
    # The split field itself is not among "other fields" — it is what was split.
    assert _jsons(outputs["main"]) == [{"id": 1, "page": 7}]


async def test_split_out_element_fields_win_a_clash() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"rows": [{"owner": "element"}], "owner": "source"})},
        params={"field": "rows", "include": "all_other_fields"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"owner": "element"}]


async def test_split_out_names_a_scalar_element_value_by_default() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"tags": ["a", "b"]})},
        params={"field": "tags"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"value": "a"}, {"value": "b"}]


async def test_split_out_destination_field_names_every_element() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"rows": [{"id": 1}, 2]})},
        params={"field": "rows", "destination_field": "row"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"row": {"id": 1}}, {"row": 2}]


async def test_split_out_walks_a_dot_path() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"data": {"rows": [{"id": 1}]}})},
        params={"field": "data.rows"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"id": 1}]


async def test_split_out_dot_path_drops_only_the_leaf_from_other_fields() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"data": {"rows": [{"id": 1}], "total": 1}, "page": 2})},
        params={"field": "data.rows", "include": "all_other_fields"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"id": 1, "data": {"total": 1}, "page": 2}]


async def test_split_out_skips_an_item_whose_path_is_missing() -> None:
    # §6.7: a missing key resolves to nothing, not an error.
    ctx = NodeTestContext(
        inputs={"main": _items({"other": 1}, {"rows": [{"id": 9}]})},
        params={"field": "rows"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"id": 9}]


async def test_split_out_raises_on_a_non_list_value() -> None:
    # The node-instance `on_error` setting decides stop/continue from here —
    # there is deliberately no second error policy on the node.
    ctx = NodeTestContext(
        inputs={"main": _items({"rows": {"id": 1}})},
        params={"field": "rows"},
    )
    with pytest.raises(ValueError, match="'rows' is a dict, not a list"):
        await SplitOutNode().execute(ctx)


async def test_split_out_emits_nothing_for_an_empty_list() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"rows": []})}, params={"field": "rows"})
    outputs = await SplitOutNode().execute(ctx)
    assert outputs == {"main": []}


async def test_split_out_carries_binary_refs_onto_every_element() -> None:
    source = Item.model_validate(
        {
            "json": {"rows": [{"id": 1}, {"id": 2}]},
            "binary": {
                "file": {
                    "id": "b1",
                    "mime_type": "text/plain",
                    "size_bytes": 3,
                    "storage_key": "ws/1/binary/b1",
                }
            },
        }
    )
    outputs = await SplitOutNode().execute(
        NodeTestContext(inputs={"main": [source]}, params={"field": "rows"})
    )
    # 1 -> N is unambiguous, so every element keeps the source's attachments.
    assert [out.binary for out in outputs["main"]] == [source.binary, source.binary]


async def test_split_out_concatenates_multiple_input_items_in_order() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"rows": [{"n": 1}, {"n": 2}]}, {"rows": [{"n": 3}]})},
        params={"field": "rows"},
    )
    outputs = await SplitOutNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"n": 1}, {"n": 2}, {"n": 3}]


async def test_split_out_requires_a_field() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"rows": [1]})}, params={})
    with pytest.raises(ValueError, match="'field' must resolve"):
        await SplitOutNode().execute(ctx)


# -- Aggregate -----------------------------------------------------------------


async def test_aggregate_collapses_every_item_into_one() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"n": 1}, {"n": 2})}, params={})
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"items": [{"n": 1}, {"n": 2}]}]


async def test_aggregate_of_nothing_is_an_empty_aggregate_not_nothing() -> None:
    # The judgement call of this node: zero input still emits one item, so a
    # downstream "post the summary" step runs and reports zero.
    outputs = await AggregateNode().execute(NodeTestContext(inputs={"main": []}, params={}))
    assert _jsons(outputs["main"]) == [{"items": []}]


async def test_aggregate_honours_output_field() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"n": 1})}, params={"output_field": "rows"})
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"rows": [{"n": 1}]}]


async def test_aggregate_groups_in_first_seen_order() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"t": "b"}, {"t": "a"}, {"t": "b"})},
        params={"mode": "group_by", "group_field": "t"},
    )
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [
        {"t": "b", "items": [{"t": "b"}, {"t": "b"}]},
        {"t": "a", "items": [{"t": "a"}]},
    ]


async def test_aggregate_keys_a_grouped_dot_path_by_its_last_segment() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"user": {"name": "ada"}})},
        params={"mode": "group_by", "group_field": "user.name", "include_items": False},
    )
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"name": "ada"}]


async def test_aggregate_groups_a_missing_path_under_null() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"t": "a"}, {"other": 1})},
        params={"mode": "group_by", "group_field": "t", "include_items": False},
    )
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"t": "a"}, {"t": None}]


async def test_aggregate_requires_a_group_field_in_group_mode() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"t": "a"})}, params={"mode": "group_by"})
    with pytest.raises(ValueError, match="'group_field' is required"):
        await AggregateNode().execute(ctx)


async def test_aggregate_computes_every_op() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"v": 4}, {"v": 1}, {"v": 7})},
        params={
            "include_items": False,
            "fields": {
                "total": {"field": "v", "op": "sum"},
                "mean": {"field": "v", "op": "avg"},
                "lowest": {"field": "v", "op": "min"},
                "highest": {"field": "v", "op": "max"},
                "how_many": {"field": "v", "op": "count"},
                "opened": {"field": "v", "op": "first"},
                "closed": {"field": "v", "op": "last"},
            },
        },
    )
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [
        {
            "total": 12,
            "mean": 4,
            "lowest": 1,
            "highest": 7,
            "how_many": 3,
            "opened": 4,
            "closed": 7,
        }
    ]


async def test_aggregate_numeric_ops_skip_non_numbers_and_empty_yields_none() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"v": 3}, {"v": "n/a"}, {"other": 1}, {"v": None})},
        params={
            "include_items": False,
            "fields": {
                "total": {"field": "v", "op": "sum"},
                "how_many": {"field": "v", "op": "count"},
                "nothing": {"field": "missing", "op": "sum"},
            },
        },
    )
    outputs = await AggregateNode().execute(ctx)
    # count is "the path resolved to something that is not null" — 3 and "n/a".
    assert _jsons(outputs["main"]) == [{"total": 3, "how_many": 2, "nothing": None}]


async def test_aggregate_rejects_an_unknown_op() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"v": 1})},
        params={"fields": {"x": {"field": "v", "op": "median"}}},
    )
    with pytest.raises(ValueError, match="op 'median'"):
        await AggregateNode().execute(ctx)


async def test_aggregate_dedupes_when_items_are_excluded() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"email": "a@x"}, {"email": "b@x"}, {"email": "a@x"})},
        params={"mode": "group_by", "group_field": "email", "include_items": False},
    )
    outputs = await AggregateNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"email": "a@x"}, {"email": "b@x"}]


async def test_aggregate_drops_binary_refs() -> None:
    source = Item.model_validate(
        {
            "json": {"n": 1},
            "binary": {
                "file": {
                    "id": "b1",
                    "mime_type": "text/plain",
                    "size_bytes": 3,
                    "storage_key": "ws/1/binary/b1",
                }
            },
        }
    )
    outputs = await AggregateNode().execute(NodeTestContext(inputs={"main": [source]}, params={}))
    # N -> 1 has no collision-free merge, so the node says so rather than guessing.
    assert outputs["main"][0].binary is None


# -- Sort ----------------------------------------------------------------------


async def test_sort_orders_by_one_key_both_ways() -> None:
    items = _items({"n": 3}, {"n": 1}, {"n": 2})
    ascending = await SortNode().execute(
        NodeTestContext(inputs={"main": items}, params={"keys": [{"field": "n"}]})
    )
    assert _jsons(ascending["main"]) == [{"n": 1}, {"n": 2}, {"n": 3}]
    descending = await SortNode().execute(
        NodeTestContext(inputs={"main": items}, params={"keys": [{"field": "n", "order": "desc"}]})
    )
    assert _jsons(descending["main"]) == [{"n": 3}, {"n": 2}, {"n": 1}]


async def test_sort_applies_keys_left_to_right() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"t": "b", "n": 1}, {"t": "a", "n": 2}, {"t": "a", "n": 1})},
        params={"keys": [{"field": "t"}, {"field": "n", "order": "desc"}]},
    )
    outputs = await SortNode().execute(ctx)
    assert _jsons(outputs["main"]) == [
        {"t": "a", "n": 2},
        {"t": "a", "n": 1},
        {"t": "b", "n": 1},
    ]


async def test_sort_is_stable_for_equal_keys() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"k": 1, "id": "first"}, {"k": 1, "id": "second"})},
        params={"keys": [{"field": "k"}]},
    )
    outputs = await SortNode().execute(ctx)
    assert [item.json_["id"] for item in outputs["main"]] == ["first", "second"]


async def test_sort_never_raises_on_mixed_types() -> None:
    # The single most likely production crash here: one stray null (or a number
    # that arrived as a string) in an otherwise numeric column.
    ctx = NodeTestContext(
        inputs={"main": _items({"v": "x"}, {"v": 2}, {"v": None}, {"v": True}, {"v": [1]})},
        params={"keys": [{"field": "v"}]},
    )
    outputs = await SortNode().execute(ctx)
    # null first, then bool, number, string, everything else.
    assert _jsons(outputs["main"]) == [{"v": None}, {"v": True}, {"v": 2}, {"v": "x"}, {"v": [1]}]


async def test_sort_puts_a_missing_field_first_ascending() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"v": 1}, {"other": 0})},
        params={"keys": [{"field": "v"}]},
    )
    outputs = await SortNode().execute(ctx)
    assert _jsons(outputs["main"]) == [{"other": 0}, {"v": 1}]


async def test_sort_with_no_keys_is_a_pass_through() -> None:
    items = _items({"n": 3}, {"n": 1})
    outputs = await SortNode().execute(NodeTestContext(inputs={"main": items}, params={}))
    assert _jsons(outputs["main"]) == [{"n": 3}, {"n": 1}]


async def test_sort_rejects_a_key_without_a_field_or_a_bad_order() -> None:
    with pytest.raises(ValueError, match="needs a 'field'"):
        await SortNode().execute(
            NodeTestContext(inputs={"main": _items({"n": 1})}, params={"keys": [{"order": "asc"}]})
        )
    with pytest.raises(ValueError, match="neither 'asc' nor 'desc'"):
        await SortNode().execute(
            NodeTestContext(
                inputs={"main": _items({"n": 1})},
                params={"keys": [{"field": "n", "order": "up"}]},
            )
        )


async def test_sort_carries_binary_refs_because_items_are_only_reordered() -> None:
    source = Item.model_validate(
        {
            "json": {"n": 1},
            "binary": {
                "file": {
                    "id": "b1",
                    "mime_type": "text/plain",
                    "size_bytes": 3,
                    "storage_key": "ws/1/binary/b1",
                }
            },
        }
    )
    outputs = await SortNode().execute(
        NodeTestContext(inputs={"main": [source]}, params={"keys": [{"field": "n"}]})
    )
    assert outputs["main"][0] is source


async def test_split_out_then_aggregate_round_trips_the_array() -> None:
    original = [{"id": 1}, {"id": 2}, {"id": 3}]
    split = await SplitOutNode().execute(
        NodeTestContext(inputs={"main": _items({"rows": original})}, params={"field": "rows"})
    )
    rejoined = await AggregateNode().execute(
        NodeTestContext(inputs={"main": split["main"]}, params={"output_field": "rows"})
    )
    assert _jsons(rejoined["main"]) == [{"rows": original}]


# -- Set Variable --------------------------------------------------------------


async def test_set_variable_buffers_every_assignment() -> None:
    ctx = NodeTestContext(
        inputs={"main": _items({"approved": "YES"})},
        params={"assignments": {"draft_ready": "YES", "retries": 3}},
    )
    outputs = await SetVariableNode().execute(ctx)
    assert ctx.variable_updates == {"draft_ready": "YES", "retries": 3}
    # A state write, not a transform: items pass through untouched.
    assert _jsons(outputs["main"]) == [{"approved": "YES"}]


async def test_set_variable_resolves_against_the_last_input_item() -> None:
    # A variable is one value per run but a node receives N items. The first is
    # arbitrary; the last is the one an author means after a sort or a filter.
    seen: list[Item | None] = []

    def record(item: Item | None) -> dict[str, Any]:
        seen.append(item)
        return {"winner": item.json_["id"] if item else None}

    ctx = NodeTestContext(
        inputs={"main": _items({"id": "first"}, {"id": "middle"}, {"id": "last"})},
        params={"assignments": record},
    )
    await SetVariableNode().execute(ctx)
    assert ctx.variable_updates == {"winner": "last"}
    assert [item.json_["id"] for item in seen if item] == ["last"]


async def test_set_variable_runs_with_no_input_items() -> None:
    # Initialising state at the top of a flow: there is nothing to resolve
    # against yet, and that is not an error.
    ctx = NodeTestContext(inputs={"main": []}, params={"assignments": {"stage": "start"}})
    outputs = await SetVariableNode().execute(ctx)
    assert ctx.variable_updates == {"stage": "start"}
    assert outputs == {"main": []}


async def test_set_variable_rejects_a_non_object_assignment() -> None:
    ctx = NodeTestContext(inputs={"main": _items({})}, params={"assignments": ["nope"]})
    with pytest.raises(ValueError, match="'assignments' must resolve to an object"):
        await SetVariableNode().execute(ctx)


async def test_set_variable_writes_nothing_when_told_nothing() -> None:
    ctx = NodeTestContext(inputs={"main": _items({"a": 1})}, params={})
    outputs = await SetVariableNode().execute(ctx)
    assert ctx.variable_updates == {}
    assert _jsons(outputs["main"]) == [{"a": 1}]
