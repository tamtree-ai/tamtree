"""`RecordSource` — a list of records a flow reads from and takes work from.

The family behind the core Records nodes (`tamtree.records_find`,
`records_claim`, `records_update`, `records_add`). A source is a spreadsheet tab,
a table, a database view: rows with named columns. The nodes own everything
that is the same for every source (the filter language, claiming a record so two
runs never take it, finding "the record this run took" again); a source owns
only how its rows are read and written.

Two ideas carry the design:

- **A record knows where it came from.** Every `Record` has a `RecordRef`, so a
  later step writes back to it without the author mapping a row number across.
  Row numbers move when someone sorts a sheet, so a ref prefers a stable id: the
  value of a key column the author named, or else Tamtree's own id kept in the
  record's `RecordMarker`. The row number is only ever a hint.
- **Tamtree's own notes stay out of the user's fields.** The marker (Tamtree's id
  for the record, and which run holds it) is stored however the source can keep
  it out of the way — a hidden column in a sheet, a metadata field elsewhere — and
  never appears in `Record.fields`.

`apply_query` is the filter and sort the nodes promise, written once, so a
source that cannot filter on its own side reads its rows and hands them over.
"""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    # `context` imports this module for `ExecutionContext.record_source`.
    from tamtree_plugin_sdk.context import ExecutionContext

__all__ = [
    "FilterOp",
    "Record",
    "RecordColumn",
    "RecordColumnType",
    "RecordConflict",
    "RecordFilter",
    "RecordMarker",
    "RecordNotFound",
    "RecordQuery",
    "RecordRef",
    "RecordSchema",
    "RecordSort",
    "RecordSource",
    "RecordSourceError",
    "apply_query",
    "matches",
]

RecordColumnType = Literal["text", "number", "date", "boolean", "choice"]

FilterOp = Literal[
    "eq",
    "ne",
    "contains",
    "not_contains",
    "starts_with",
    "is_empty",
    "not_empty",
    "gt",
    "gte",
    "lt",
    "lte",
    "in",
    "not_in",
]


class RecordColumn(BaseModel):
    """One column, as the source can tell it. `choices` are the values a
    column allows when the source knows them (a sheet's dropdown validation),
    which is what lets the editor offer `TODO / DONE` instead of a text box."""

    model_config = ConfigDict(extra="forbid")

    name: str
    type: RecordColumnType = "text"
    choices: list[str] | None = None


class RecordSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    columns: list[RecordColumn]
    # Changes whenever the column names or their order change, so a step can
    # tell "the sheet I was set up against" from "a sheet someone edited".
    fingerprint: str = ""

    def column(self, name: str) -> RecordColumn | None:
        return next((column for column in self.columns if column.name == name), None)


class RecordFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str
    op: FilterOp = "eq"
    value: Any = None


class RecordSort(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str
    direction: Literal["asc", "desc"] = "asc"


class RecordQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: list[RecordFilter] = Field(default_factory=list)
    match: Literal["all", "any"] = "all"
    sort: list[RecordSort] = Field(default_factory=list)
    limit: int | None = Field(default=None, ge=1)
    # Only the records whose marker says this run holds them — how Update
    # record finds "the record this run took" with nothing mapped across.
    claimed_by: str | None = None


class RecordMarker(BaseModel):
    """Tamtree's own note on a record, kept out of the user's fields."""

    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    claimed_by: str | None = None  # the run that holds the record
    claimed_at: datetime.datetime | None = None
    # What the claim overwrote in the user's columns (`{"Status": "TODO"}`), so
    # giving the record back puts exactly that back.
    previous: dict[str, Any] | None = None


class RecordRef(BaseModel):
    """Where a record lives, in a form a later step can write back to.

    Resolved by a source in this order: `key_column` = `id` when a key column
    was named; else the marker id `id`; else `hint` (a row number), which a
    source only trusts together with an `expect` check, because rows move.
    """

    model_config = ConfigDict(extra="forbid")

    source: str
    location: dict[str, Any]
    id: str | None = None
    key_column: str | None = None
    hint: int | None = None


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: RecordRef
    fields: dict[str, Any]
    marker: RecordMarker = Field(default_factory=RecordMarker)


class RecordSourceError(Exception):
    """A source could not do what was asked; the message is for the author."""


class RecordNotFound(RecordSourceError):
    """The record a ref points at is no longer there."""


class RecordConflict(RecordSourceError):
    """The record no longer holds the values the write expected — someone, or
    another run, changed it first. Claiming treats this as "taken", not as an
    error."""


@runtime_checkable
class RecordSource(Protocol):
    """Reads and writes one kind of record list. Registered under
    `tamtree.record_sources`.

    Contract (enforced by `RecordSourceContract`):

    - `find` applies the whole `RecordQuery`: filters, match, sort, limit and
      `claimed_by`. A source that cannot filter on its side reads its rows and
      calls `apply_query`, so every source filters exactly alike.
    - `update` writes only the named fields and leaves the others as they are.
      With `expect`, it first checks the record still holds those values and
      raises `RecordConflict` if not. With `marker`, it replaces the record's
      marker; a marker written without an `id` keeps the record's existing id,
      or gets a new one, so a marked record always has one. A ref that resolves
      to nothing raises `RecordNotFound`.
    - `append` adds one record and returns it with a usable ref.
    - The marker never appears in `Record.fields`.
    - All HTTP goes through `ctx.http()`, so the egress policy applies.

    `location` is the source's own address for a list (`{"spreadsheet_id": …,
    "sheet": …}`), passed through from the step's params untouched.
    """

    name: ClassVar[str]  # "google_sheets", …
    credential_types: ClassVar[tuple[str, ...]]  # connection types it accepts

    async def schema(self, ctx: ExecutionContext, location: Mapping[str, Any]) -> RecordSchema: ...

    async def find(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        query: RecordQuery,
        *,
        key_column: str | None = None,
    ) -> list[Record]: ...

    async def update(
        self,
        ctx: ExecutionContext,
        ref: RecordRef,
        fields: Mapping[str, Any],
        *,
        expect: Mapping[str, Any] | None = None,
        marker: RecordMarker | None = None,
    ) -> Record: ...

    async def append(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        fields: Mapping[str, Any],
        *,
        key_column: str | None = None,
    ) -> Record: ...


# -- the shared filter ---------------------------------------------------------
#
# Spreadsheet cells arrive as text more often than not ("12", "2026-10-23",
# "TRUE"), so comparisons coerce rather than compare raw: numbers as numbers,
# dates as dates, and text case-insensitively with surrounding spaces ignored —
# a `Status` of "todo " is the TODO an author meant, not a miss to debug at 3am.


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return "" if value is None else str(value).strip().casefold()


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _date(value: Any) -> datetime.datetime | None:
    if isinstance(value, datetime.datetime):
        moment = value
    elif isinstance(value, datetime.date):
        moment = datetime.datetime(value.year, value.month, value.day)
    elif isinstance(value, str) and value.strip():
        try:
            moment = datetime.datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    else:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.UTC)


def _sort_key(value: Any) -> tuple[int, Any]:
    """Numbers, then dates, then text; empty cells last whichever way it sorts."""
    if _is_empty(value):
        return (3, "")
    number = _number(value)
    if number is not None:
        return (0, number)
    moment = _date(value)
    if moment is not None:
        return (1, moment.timestamp())
    return (2, _text(value))


def _compare(left: Any, right: Any) -> int | None:
    """-1/0/1 when the two compare as numbers, then as dates; else None."""
    for convert in (_number, _date):
        a, b = convert(left), convert(right)
        if a is not None and b is not None:
            return (a > b) - (a < b)  # type: ignore[operator]
    return None


def _equal(left: Any, right: Any) -> bool:
    ordered = _compare(left, right)
    if ordered is not None:
        return ordered == 0
    return _text(left) == _text(right)


def _values(value: Any) -> list[Any]:
    if isinstance(value, list | tuple | set):
        return list(value)
    if isinstance(value, str) and "," in value:
        return [part for part in value.split(",")]
    return [value]


def matches(fields: Mapping[str, Any], condition: RecordFilter) -> bool:
    """Whether one record's fields satisfy one filter."""
    cell = fields.get(condition.column)
    op, want = condition.op, condition.value
    if op == "is_empty":
        return _is_empty(cell)
    if op == "not_empty":
        return not _is_empty(cell)
    if op == "eq":
        return _equal(cell, want)
    if op == "ne":
        return not _equal(cell, want)
    if op == "contains":
        return _text(want) in _text(cell)
    if op == "not_contains":
        return _text(want) not in _text(cell)
    if op == "starts_with":
        return _text(cell).startswith(_text(want))
    if op == "in":
        return any(_equal(cell, option) for option in _values(want))
    if op == "not_in":
        return not any(_equal(cell, option) for option in _values(want))
    ordered = _compare(cell, want)
    if ordered is None:
        return False  # an empty or non-numeric cell is never greater than 5
    return {"gt": ordered > 0, "gte": ordered >= 0, "lt": ordered < 0, "lte": ordered <= 0}[op]


def apply_query(records: Iterable[Record], query: RecordQuery) -> list[Record]:
    """Filter, sort and limit, exactly as every source must (see `RecordSource`).

    Sorting is stable, so records the sort keys tie on keep their source order —
    "oldest first" on a sheet without a date column is simply top to bottom.
    """
    combine = all if query.match == "all" else any
    kept = [
        record
        for record in records
        if (query.claimed_by is None or record.marker.claimed_by == query.claimed_by)
        and (not query.filters or combine(matches(record.fields, f) for f in query.filters))
    ]
    for order in reversed(query.sort):
        column = order.column

        def key(record: Record, column: str = column) -> tuple[int, Any]:
            return _sort_key(record.fields.get(column))

        empty = [r for r in kept if _is_empty(r.fields.get(column))]
        filled = sorted(
            (r for r in kept if not _is_empty(r.fields.get(column))),
            key=key,
            reverse=order.direction == "desc",
        )
        kept = filled + empty
    return kept if query.limit is None else kept[: query.limit]
