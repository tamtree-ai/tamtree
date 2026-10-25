"""sheet-records SR4.1/SR4.2 — the record trigger and the sheet owner's columns.

The trigger's engine half (minting run ids, admission) is tested in the engine
package; here is what the node decides: which records are new, that taking them
names the run, and that a record is started for once until it matches afresh.
"""

from typing import Any

from tamtree_nodes.records import (
    RECORD_KEY,
    RecordTriggerNode,
    TakeNextRecordNode,
    UpdateRecordNode,
    record_key,
)
from tamtree_plugin_sdk import Item
from tamtree_plugin_sdk.testing import FakeExecutionContext, InMemoryRecordSource

LIST = {"table": "videos"}
TODO = [{"column": "Status", "value": "TODO"}]


def _videos() -> InMemoryRecordSource:
    return InMemoryRecordSource(
        {
            "videos": [
                {"Title": "Coffee", "Status": "TODO"},
                {"Title": "Tea", "Status": "DONE"},
                {"Title": "Cocoa", "Status": "TODO"},
            ]
        }
    )


def _ctx(
    records: InMemoryRecordSource,
    *,
    run_id: str = "check",
    inputs: list[Item] | None = None,
    run_url: str | None = None,
    **params: Any,
) -> FakeExecutionContext:
    return FakeExecutionContext(
        run_id=run_id,
        inputs={"main": inputs if inputs is not None else []},
        params={"source": "memory", "location": LIST, "filters": TODO, **params},
        record_sources={"memory": records},
        run_url=run_url,
    )


async def test_the_first_check_offers_what_already_matches() -> None:
    check = await RecordTriggerNode().check(_ctx(_videos()), seen=[], baselined=False)
    assert [r.fields["Title"] for r in check.new] == ["Coffee", "Cocoa"]
    assert check.seen == []


async def test_only_new_from_now_on_remembers_and_offers_nothing() -> None:
    check = await RecordTriggerNode().check(
        _ctx(_videos(), existing="skip"), seen=[], baselined=False
    )
    assert check.new == []
    assert len(check.seen) == 2


async def test_a_record_started_for_is_not_offered_again_while_it_still_matches() -> None:
    source = _videos()
    trigger = RecordTriggerNode()
    first = await trigger.check(_ctx(source), seen=[], baselined=False)
    held = await trigger.claim(_ctx(source, run_id="run_1"), first.new[:1])
    assert [r.fields["Title"] for r in held] == ["Coffee"]
    assert source.markers("videos")[0].claimed_by == "run_1"

    # The run finished without changing Status: it still matches, and it is
    # remembered, so it is not started for again.
    await UpdateRecordNode().execute(_ctx(source, run_id="run_1", inputs=[Item()], fields={}))
    seen = [record_key(r) for r in held]
    again = await trigger.check(_ctx(source), seen=seen, baselined=True)
    assert [r.fields["Title"] for r in again.new] == ["Cocoa"]
    assert again.seen == seen


async def test_a_record_held_by_another_run_waits() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(_ctx(source, run_id="other", inputs=[Item()]))
    check = await RecordTriggerNode().check(_ctx(source), seen=[], baselined=True)
    assert [r.fields["Title"] for r in check.new] == ["Cocoa"]


async def test_at_most_per_check() -> None:
    check = await RecordTriggerNode().check(
        _ctx(_videos(), max_per_check=1), seen=[], baselined=True
    )
    assert len(check.new) == 1


async def test_a_run_not_started_gets_its_record_back_untouched() -> None:
    source = _videos()
    trigger = RecordTriggerNode()
    params: dict[str, Any] = {
        "claim_column": "Status",
        "if_run_fails": "mark",
        "error_column": "Error",
    }
    check = await trigger.check(_ctx(source, **params), seen=[], baselined=True)
    await trigger.claim(_ctx(source, run_id="run_1", **params), check.new[:1])
    assert source.rows("videos")[0]["Status"] == "In progress"

    released = await trigger.release_claims(
        _ctx(source, run_id="run_1", **params), outcome="not_started"
    )
    assert released == 1
    assert source.rows("videos")[0] == {"Title": "Coffee", "Status": "TODO"}


async def test_fired_items_pass_through() -> None:
    fired = [Item.model_validate({"json": {"Title": "Coffee"}})]
    out = await RecordTriggerNode().execute(_ctx(_videos(), inputs=fired))
    assert out["main"] == fired


async def test_run_by_hand_it_takes_the_next_record() -> None:
    source = _videos()
    out = await RecordTriggerNode().execute(_ctx(source, run_id="manual"))
    assert [item.json_["Title"] for item in out["main"]] == ["Coffee"]
    assert out["main"][0].json_[RECORD_KEY]["source"] == "memory"
    assert source.markers("videos")[0].claimed_by == "manual"


# -- the sheet owner's columns (SR4.2) ------------------------------------------------


async def test_taking_a_record_writes_a_link_to_the_run() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(
        _ctx(
            source,
            run_id="run_1",
            inputs=[Item()],
            run_link_column="Last run",
            run_url="https://app.example/runs/run_1",
        )
    )
    assert source.rows("videos")[0]["Last run"] == "https://app.example/runs/run_1"


async def test_without_a_public_address_the_link_is_the_run_id() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(
        _ctx(source, run_id="run_1", inputs=[Item()], run_link_column="Last run")
    )
    assert source.rows("videos")[0]["Last run"] == "run_1"


async def test_update_record_can_stamp_the_time() -> None:
    source = _videos()
    await TakeNextRecordNode().execute(_ctx(source, run_id="run_1", inputs=[Item()]))
    await UpdateRecordNode().execute(
        _ctx(
            source,
            run_id="run_1",
            inputs=[Item()],
            fields={"Status": "DONE"},
            processed_at_column="Processed at",
        )
    )
    row = source.rows("videos")[0]
    assert row["Status"] == "DONE"
    assert len(row["Processed at"]) == len("2026-10-23 12:00:00")


async def test_a_put_back_record_says_why_in_the_error_column() -> None:
    source = _videos()
    params: dict[str, Any] = {"claim_column": "Status", "error_column": "Error"}
    await TakeNextRecordNode().execute(_ctx(source, run_id="run_1", inputs=[Item()], **params))
    await TakeNextRecordNode().release_claims(
        _ctx(source, run_id="run_1", **params), outcome="failed", error="The video API timed out."
    )
    assert source.rows("videos")[0] == {
        "Title": "Coffee",
        "Status": "TODO",
        "Error": "The video API timed out.",
    }
