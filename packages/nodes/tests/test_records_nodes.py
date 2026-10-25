"""sheet-records — the Records nodes over `InMemoryRecordSource`.

The video-queue journey is the spine: a nightly run takes the next TODO row,
the next night's run takes the one after it, and Update record marks each done
without anything mapped across.
"""

import datetime
from typing import Any

import pytest
from tamtree_nodes.records import (
    RECORD_KEY,
    AddRecordNode,
    FindRecordsNode,
    TakeNextRecordNode,
    UpdateRecordNode,
)
from tamtree_plugin_sdk import Item, RecordMarker, RecordQuery, StepExecutionError
from tamtree_plugin_sdk.testing import FakeExecutionContext, InMemoryRecordSource

LIST = {"table": "videos"}


def _videos() -> InMemoryRecordSource:
    return InMemoryRecordSource(
        {
            "videos": [
                {"Title": "Coffee", "Status": "TODO", "Order": 2},
                {"Title": "Tea", "Status": "DONE", "Order": 1},
                {"Title": "Cocoa", "Status": "TODO", "Order": 1},
            ]
        }
    )


def _ctx(
    records: InMemoryRecordSource,
    *,
    run_id: str = "run_1",
    inputs: list[Item] | None = None,
    dry_run: bool = False,
    **params: Any,
) -> FakeExecutionContext:
    return FakeExecutionContext(
        run_id=run_id,
        inputs={"main": inputs if inputs is not None else [Item()]},
        params={"source": "memory", "location": LIST, **params},
        record_sources={"memory": records},
        dry_run=dry_run,
    )


TODO = [{"column": "Status", "value": "TODO"}]
OLDEST = [{"column": "Order"}]


def _titles(items: list[Item]) -> list[Any]:
    return [item.json_["Title"] for item in items]


# -- Take next record ---------------------------------------------------------------


async def test_take_next_claims_the_first_match_in_order() -> None:
    source = _videos()
    out = await TakeNextRecordNode().execute(
        _ctx(source, filters=TODO, sort=OLDEST, claim_column="Status")
    )
    assert _titles(out["main"]) == ["Cocoa"]
    assert out["main"][0].json_[RECORD_KEY]["source"] == "memory"
    assert source.rows("videos")[2]["Status"] == "In progress"
    assert source.markers("videos")[2].claimed_by == "run_1"


async def test_the_next_run_takes_the_next_record() -> None:
    source = _videos()
    params: dict[str, Any] = {"filters": TODO, "sort": OLDEST}
    await TakeNextRecordNode().execute(_ctx(source, run_id="night_1", **params))
    out = await TakeNextRecordNode().execute(_ctx(source, run_id="night_2", **params))
    assert _titles(out["main"]) == ["Coffee"], "a record another run holds is skipped"


async def test_a_retried_step_takes_the_same_record_again() -> None:
    source = _videos()
    node, ctx = TakeNextRecordNode(), _ctx(source, filters=TODO, sort=OLDEST)
    first = await node.execute(ctx)
    again = await node.execute(ctx)
    assert _titles(again["main"]) == _titles(first["main"]) == ["Cocoa"]
    assert [m.claimed_by for m in source.markers("videos")].count("run_1") == 1


async def test_nothing_to_take_routes_the_input_to_none() -> None:
    source = _videos()
    trigger = Item.model_validate({"json": {"fired_at": "02:00"}})
    out = await TakeNextRecordNode().execute(
        _ctx(source, inputs=[trigger], filters=[{"column": "Status", "value": "ARCHIVED"}])
    )
    assert out["main"] == []
    assert [item.json_ for item in out["none"]] == [{"fired_at": "02:00"}]


async def test_take_several() -> None:
    source = _videos()
    out = await TakeNextRecordNode().execute(_ctx(source, filters=TODO, count=5))
    assert sorted(_titles(out["main"])) == ["Cocoa", "Coffee"]


async def test_a_record_whose_run_died_is_offered_again_after_the_lease() -> None:
    source = _videos()
    params: dict[str, Any] = {
        "filters": TODO,
        "sort": OLDEST,
        "claim_column": "Status",
        "lease_minutes": 60,
    }
    await TakeNextRecordNode().execute(_ctx(source, run_id="died", **params))
    (cocoa,) = await source.find(FakeExecutionContext(), LIST, RecordQuery(claimed_by="died"))
    long_ago = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=2)
    stale = RecordMarker(id=cocoa.marker.id, claimed_by="died", claimed_at=long_ago)
    await source.update(FakeExecutionContext(), cocoa.ref, {}, marker=stale)

    out = await TakeNextRecordNode().execute(_ctx(source, run_id="next", **params))
    assert _titles(out["main"]) == ["Cocoa"], "still 'In progress', but its claim ran out"


async def test_a_dry_run_reports_the_claim_and_writes_nothing() -> None:
    source = _videos()
    ctx = _ctx(source, dry_run=True, filters=TODO, sort=OLDEST, claim_column="Status")
    out = await TakeNextRecordNode().execute(ctx)
    assert _titles(out["main"]) == ["Cocoa"]
    assert ctx.sent is not None and ctx.sent["kind"] == "record_claim"
    assert source.writes == []


async def test_an_unknown_source_names_itself() -> None:
    ctx = _ctx(_videos(), source="airtable")
    with pytest.raises(ValueError, match="airtable"):
        await TakeNextRecordNode().execute(ctx)


# -- Update record --------------------------------------------------------------------


async def test_update_writes_to_the_record_this_run_took_and_releases_it() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(_ctx(source, filters=TODO, sort=OLDEST))
    video = Item.model_validate({"json": {"url": "https://youtu.be/x"}})
    out = await UpdateRecordNode().execute(
        _ctx(source, inputs=[video], fields={"Status": "DONE", "Video": "https://youtu.be/x"})
    )
    assert _titles(out["main"]) == ["Cocoa"]
    assert source.rows("videos")[2] == {
        "Title": "Cocoa",
        "Status": "DONE",
        "Order": 1,
        "Video": "https://youtu.be/x",
    }
    assert source.markers("videos")[2].claimed_by is None
    assert source.markers("videos")[2].id, "Tamtree's id for the record is kept"


async def test_a_progress_update_keeps_the_claim() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(_ctx(source, filters=TODO))
    await UpdateRecordNode().execute(_ctx(source, fields={"Status": "Rendering"}, release=False))
    assert source.markers("videos")[0].claimed_by == "run_1"


async def test_update_without_a_taken_record_says_what_to_add() -> None:
    with pytest.raises(StepExecutionError, match="Take next record"):
        await UpdateRecordNode().execute(_ctx(_videos(), fields={"Status": "DONE"}))


async def test_update_the_record_each_item_came_from() -> None:
    source = _videos()
    found = await FindRecordsNode().execute(_ctx(source, filters=TODO, key_column="Title"))
    out = await UpdateRecordNode().execute(
        _ctx(source, inputs=found["main"], target="item", fields={"Status": "Queued"})
    )
    assert sorted(_titles(out["main"])) == ["Cocoa", "Coffee"]
    assert [r["Status"] for r in source.rows("videos")] == ["Queued", "DONE", "Queued"]


async def test_update_by_matching_a_column_and_add_when_missing() -> None:
    source = _videos()
    await UpdateRecordNode().execute(
        _ctx(source, target="match", match_column="Title", match_value="Tea", fields={"Order": 5})
    )
    assert source.rows("videos")[1]["Order"] == 5
    await UpdateRecordNode().execute(
        _ctx(
            source,
            target="match",
            match_column="Title",
            match_value="Matcha",
            add_if_missing=True,
            fields={"Status": "TODO"},
        )
    )
    assert source.rows("videos")[-1] == {"Title": "Matcha", "Status": "TODO"}


async def test_a_missing_match_without_add_fails_clearly() -> None:
    ctx = _ctx(_videos(), target="match", match_column="Title", match_value="Nope", fields={})
    with pytest.raises(StepExecutionError, match="Nope"):
        await UpdateRecordNode().execute(ctx)


async def test_a_dry_run_update_writes_nothing() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(_ctx(source, filters=TODO))
    writes = len(source.writes)
    ctx = _ctx(source, dry_run=True, fields={"Status": "DONE"})
    out = await UpdateRecordNode().execute(ctx)
    assert out["main"][0].json_["Status"] == "DONE"
    assert ctx.sent is not None and ctx.sent["kind"] == "record_update"
    assert len(source.writes) == writes


# -- Find and Add ------------------------------------------------------------------------


async def test_find_reads_without_changing_anything() -> None:
    source = _videos()
    out = await FindRecordsNode().execute(_ctx(source, filters=TODO, sort=OLDEST))
    assert _titles(out["main"]) == ["Cocoa", "Coffee"]
    assert out["none"] == []
    assert source.writes == []


async def test_find_with_no_match_passes_the_input_to_none() -> None:
    lookup = Item.model_validate({"json": {"email": "x@example.com"}})
    out = await FindRecordsNode().execute(
        _ctx(_videos(), inputs=[lookup], filters=[{"column": "Title", "value": "Nope"}])
    )
    assert out["main"] == [] and out["none"] == [lookup]


async def test_find_limit_zero_returns_everything() -> None:
    out = await FindRecordsNode().execute(_ctx(_videos(), limit=0))
    assert len(out["main"]) == 3


async def test_add_appends_one_record_per_item() -> None:
    source = _videos()
    items = [
        Item.model_validate({"json": {"t": "Chai"}}),
        Item.model_validate({"json": {"t": "Mate"}}),
    ]
    ctx = _ctx(source, inputs=items, fields={"Title": "x", "Status": "TODO"})
    out = await AddRecordNode().execute(ctx)
    assert len(out["main"]) == 2 and len(source.rows("videos")) == 5
    assert RECORD_KEY in out["main"][0].json_


# -- giving records back (batch 2) ---------------------------------------------------------


async def test_nothing_to_take_says_so_as_information() -> None:
    ctx = _ctx(_videos(), filters=[{"column": "Status", "value": "ARCHIVED"}])
    await TakeNextRecordNode().execute(ctx)
    assert ctx.findings == [
        {"level": "info", "message": "Nothing to take: no record matches right now."}
    ]


async def test_release_puts_back_exactly_what_the_claim_overwrote() -> None:
    source = _videos()
    params: dict[str, Any] = {"filters": TODO, "sort": OLDEST, "claim_column": "Status"}
    await TakeNextRecordNode().execute(_ctx(source, **params))
    released = await TakeNextRecordNode().release_claims(_ctx(source, **params), outcome="failed")
    assert released == 1
    assert source.rows("videos")[2]["Status"] == "TODO"
    assert source.markers("videos")[2].claimed_by is None


async def test_a_record_taken_over_from_a_dead_run_goes_back_to_todo() -> None:
    """Not to the dead run's "In progress": the original value travels with the claim."""
    source = _videos()
    params: dict[str, Any] = {
        "filters": TODO,
        "sort": OLDEST,
        "claim_column": "Status",
        "lease_minutes": 60,
    }
    await TakeNextRecordNode().execute(_ctx(source, run_id="died", **params))
    (cocoa,) = await source.find(FakeExecutionContext(), LIST, RecordQuery(claimed_by="died"))
    long_ago = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=2)
    stale = cocoa.marker.model_copy(update={"claimed_at": long_ago})
    await source.update(FakeExecutionContext(), cocoa.ref, {}, marker=stale)

    await TakeNextRecordNode().execute(_ctx(source, run_id="next", **params))
    await TakeNextRecordNode().release_claims(
        _ctx(source, run_id="next", **params), outcome="failed"
    )
    assert source.rows("videos")[2]["Status"] == "TODO"


async def test_mark_failed_writes_the_failed_value_and_the_reason() -> None:
    source = _videos()
    params: dict[str, Any] = {
        "filters": TODO,
        "claim_column": "Status",
        "if_run_fails": "mark",
        "error_column": "Notes",
    }
    await TakeNextRecordNode().execute(_ctx(source, **params))
    await TakeNextRecordNode().release_claims(
        _ctx(source, **params), outcome="failed", error="Render timed out"
    )
    assert source.rows("videos")[0] == {
        "Title": "Coffee",
        "Status": "Failed",
        "Order": 2,
        "Notes": "Render timed out",
    }


async def test_a_run_that_took_nothing_releases_nothing() -> None:
    source = _videos()
    assert await TakeNextRecordNode().release_claims(_ctx(source), outcome="failed") == 0
    assert source.writes == []
