"""sheet-records — `tamtree.record_sources`, the family behind the Records nodes.

The §20 "proven to fire" standard applies to the contract base: it runs against
the conforming `InMemoryRecordSource` *and* against deliberately broken sources,
so a base that silently asserts nothing cannot pass this file.
"""

from collections.abc import Mapping
from typing import Any, ClassVar

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import (
    ExecutionContext,
    Record,
    RecordColumn,
    RecordFilter,
    RecordMarker,
    RecordQuery,
    RecordRef,
    RecordSort,
    RecordSource,
    apply_query,
)
from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS, GROUP_RECORD_SOURCES
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import (
    FakeExecutionContext,
    InMemoryRecordSource,
    RecordSourceContract,
)
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS

# -- the reference source passes its own contract ---------------------------------


class TestInMemoryRecordSource(RecordSourceContract):
    def make_source(self) -> RecordSource:
        return InMemoryRecordSource()


# -- broken sources the contract must catch ----------------------------------------


class _IgnoresExpect(InMemoryRecordSource):
    async def update(
        self,
        ctx: ExecutionContext,
        ref: RecordRef,
        fields: Mapping[str, Any],
        *,
        expect: Mapping[str, Any] | None = None,
        marker: RecordMarker | None = None,
    ) -> Record:
        return await super().update(ctx, ref, fields, marker=marker)


class _LeaksTheMarker(InMemoryRecordSource):
    async def find(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        query: RecordQuery,
        *,
        key_column: str | None = None,
    ) -> list[Record]:
        found = await super().find(ctx, location, query, key_column=key_column)
        return [
            r.model_copy(update={"fields": {**r.fields, "_tamtree": r.marker.id}}) for r in found
        ]


class _IgnoresSort(InMemoryRecordSource):
    async def find(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        query: RecordQuery,
        *,
        key_column: str | None = None,
    ) -> list[Record]:
        unsorted = query.model_copy(update={"sort": []})
        return await super().find(ctx, location, unsorted, key_column=key_column)


@pytest.mark.parametrize(
    ("broken", "test"),
    [
        (_IgnoresExpect, "test_a_stale_expectation_is_a_conflict"),
        (_LeaksTheMarker, "test_the_marker_round_trips_and_stays_out_of_the_fields"),
        (_IgnoresSort, "test_find_filters_sorts_and_limits"),
    ],
)
async def test_the_contract_catches_a_broken_source(
    broken: type[InMemoryRecordSource], test: str
) -> None:
    class Suite(RecordSourceContract):
        def make_source(self) -> RecordSource:
            return broken()

    with pytest.raises((AssertionError, pytest.fail.Exception)):
        await getattr(Suite(), test)()


# -- the family is wired like its siblings ------------------------------------------


def test_the_group_is_a_code_only_family() -> None:
    assert GROUP_RECORD_SOURCES in ENTRY_POINT_GROUPS
    assert KIND_BY_GROUP[GROUP_RECORD_SOURCES] == "record_source"
    assert SUPPORTED_TIERS[GROUP_RECORD_SOURCES] == frozenset({"code"})


def test_the_registry_resolves_a_source_by_name() -> None:
    registry = PluginRegistry()
    source = InMemoryRecordSource()
    registry.register(GROUP_RECORD_SOURCES, "memory", source, plugin="p")
    assert registry.record_sources() == {"memory": source}


def test_a_non_conforming_source_is_refused() -> None:
    class NotASource:
        name: ClassVar[str] = "broken"

    with pytest.raises(PluginRefusedError, match="RecordSource"):
        PluginRegistry().register(GROUP_RECORD_SOURCES, "broken", NotASource(), plugin="p")


def test_the_context_hands_over_the_source() -> None:
    source = InMemoryRecordSource()
    ctx = FakeExecutionContext(record_sources={"memory": source})
    assert isinstance(ctx, ExecutionContext)
    assert ctx.record_source("memory") is source
    assert ctx.record_source("nope") is None


# -- the shared filter ---------------------------------------------------------------


def _records(*rows: dict[str, Any]) -> list[Record]:
    ref = RecordRef(source="memory", location={"table": "t"})
    return [
        Record(ref=ref.model_copy(update={"hint": i + 1}), fields=row) for i, row in enumerate(rows)
    ]


def _titles(records: list[Record]) -> list[Any]:
    return [r.fields["Title"] for r in records]


def test_text_compares_ignoring_case_and_spaces() -> None:
    rows = _records({"Title": "a", "Status": "todo "}, {"Title": "b", "Status": "DONE"})
    query = RecordQuery(filters=[RecordFilter(column="Status", value="TODO")])
    assert _titles(apply_query(rows, query)) == ["a"]


def test_numbers_and_dates_compare_as_numbers_and_dates() -> None:
    rows = _records(
        {"Title": "a", "Views": "1,200", "When": "2026-10-01"},
        {"Title": "b", "Views": "90", "When": "2026-09-01"},
        {"Title": "c", "Views": "", "When": ""},
    )
    many = RecordQuery(filters=[RecordFilter(column="Views", op="gt", value=100)])
    assert _titles(apply_query(rows, many)) == ["a"]
    recent = RecordQuery(filters=[RecordFilter(column="When", op="gte", value="2026-09-15")])
    assert _titles(apply_query(rows, recent)) == ["a"]


def test_any_or_all_and_the_empty_operators() -> None:
    rows = _records({"Title": "a", "Status": ""}, {"Title": "b", "Status": "DONE"})
    blank = RecordQuery(filters=[RecordFilter(column="Status", op="is_empty")])
    assert _titles(apply_query(rows, blank)) == ["a"]
    either = RecordQuery(
        match="any",
        filters=[
            RecordFilter(column="Status", op="is_empty"),
            RecordFilter(column="Status", op="in", value=["DONE", "Failed"]),
        ],
    )
    assert _titles(apply_query(rows, either)) == ["a", "b"]


def test_sort_is_stable_with_empty_cells_last() -> None:
    rows = _records(
        {"Title": "a", "Order": ""}, {"Title": "b", "Order": "2"}, {"Title": "c", "Order": "1"}
    )
    up = RecordQuery(sort=[RecordSort(column="Order")])
    assert _titles(apply_query(rows, up)) == ["c", "b", "a"]
    down = RecordQuery(sort=[RecordSort(column="Order", direction="desc")])
    assert _titles(apply_query(rows, down)) == ["b", "c", "a"]


async def test_declared_columns_carry_their_choices() -> None:
    choices = [RecordColumn(name="Status", type="choice", choices=["TODO", "DONE"])]
    source = InMemoryRecordSource({"t": []}, columns={"t": choices})
    schema = await source.schema(FakeExecutionContext(), {"table": "t"})
    status = schema.column("Status")
    assert status is not None and status.choices == ["TODO", "DONE"]
