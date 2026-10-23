"""`InMemoryRecordSource` — a `RecordSource` over plain dicts, for tests.

What the Records node tests, the engine tests and a step test's stubs run
against: tables of rows held in memory, keyed by `location["table"]`. It honours
the whole `RecordSource` contract (it is the reference the contract suite is
checked against), so a test that passes here is testing the nodes, not a
shortcut.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar

from tamtree_plugin_sdk.context import ExecutionContext
from tamtree_plugin_sdk.records import (
    Record,
    RecordColumn,
    RecordConflict,
    RecordFilter,
    RecordMarker,
    RecordNotFound,
    RecordQuery,
    RecordRef,
    RecordSchema,
    RecordSourceError,
    apply_query,
    matches,
)

__all__ = ["InMemoryRecordSource"]


@dataclass
class _Row:
    fields: dict[str, Any]
    marker: RecordMarker = field(default_factory=RecordMarker)


def _table(location: Mapping[str, Any]) -> str:
    table = str(location.get("table") or "").strip()
    if not table:
        raise RecordSourceError("choose a table for this step")
    return table


class InMemoryRecordSource:
    """Registered as `memory` in tests; never in a real registry."""

    name: ClassVar[str] = "memory"
    credential_types: ClassVar[tuple[str, ...]] = ()

    def __init__(
        self,
        tables: Mapping[str, list[dict[str, Any]]] | None = None,
        *,
        columns: Mapping[str, list[RecordColumn]] | None = None,
    ) -> None:
        self._tables: dict[str, list[_Row]] = {
            name: [_Row(dict(row)) for row in rows] for name, rows in (tables or {}).items()
        }
        self._columns = {name: list(cols) for name, cols in (columns or {}).items()}
        # Every write, in order, as (table, fields written) — what a test
        # asserts on when it cares that something was *not* written.
        self.writes: list[tuple[str, dict[str, Any]]] = []

    # -- test helpers ----------------------------------------------------------

    def rows(self, table: str) -> list[dict[str, Any]]:
        return [dict(row.fields) for row in self._tables.get(table, [])]

    def markers(self, table: str) -> list[RecordMarker]:
        return [row.marker.model_copy() for row in self._tables.get(table, [])]

    # -- the contract ----------------------------------------------------------

    def _rows(self, location: Mapping[str, Any]) -> tuple[str, list[_Row]]:
        table = _table(location)
        if table not in self._tables:
            raise RecordSourceError(f"there is no table {table!r}")
        return table, self._tables[table]

    def _record(self, table: str, index: int, row: _Row, key_column: str | None) -> Record:
        key = row.fields.get(key_column) if key_column else None
        keyed = key_column is not None and key not in (None, "")
        return Record(
            ref=RecordRef(
                source=self.name,
                location={"table": table},
                id=str(key).strip() if keyed else row.marker.id,
                key_column=key_column if keyed else None,
                hint=index + 1,
            ),
            fields=dict(row.fields),
            marker=row.marker.model_copy(),
        )

    def _resolve(self, ref: RecordRef) -> tuple[str, int, _Row]:
        table, rows = self._rows(ref.location)
        for index, row in enumerate(rows):
            if ref.id is None:
                break
            held = str(row.fields.get(ref.key_column, "")).strip() if ref.key_column else None
            if (held if ref.key_column else row.marker.id) == ref.id:
                return table, index, row
        if ref.id is None and ref.hint is not None and 1 <= ref.hint <= len(rows):
            return table, ref.hint - 1, rows[ref.hint - 1]
        raise RecordNotFound(f"the record {ref.id or ref.hint!r} is no longer in {table!r}")

    async def schema(self, ctx: ExecutionContext, location: Mapping[str, Any]) -> RecordSchema:
        table, rows = self._rows(location)
        columns = self._columns.get(table)
        if columns is None:
            names: dict[str, None] = {}
            for row in rows:
                names.update(dict.fromkeys(row.fields))
            columns = [RecordColumn(name=name) for name in names]
        digest = hashlib.sha256("\x1f".join(c.name for c in columns).encode()).hexdigest()
        return RecordSchema(columns=columns, fingerprint=digest[:16])

    async def find(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        query: RecordQuery,
        *,
        key_column: str | None = None,
    ) -> list[Record]:
        table, rows = self._rows(location)
        records = [self._record(table, index, row, key_column) for index, row in enumerate(rows)]
        return apply_query(records, query)

    async def update(
        self,
        ctx: ExecutionContext,
        ref: RecordRef,
        fields: Mapping[str, Any],
        *,
        expect: Mapping[str, Any] | None = None,
        marker: RecordMarker | None = None,
    ) -> Record:
        table, index, row = self._resolve(ref)
        for column, value in (expect or {}).items():
            if not matches(row.fields, RecordFilter(column=column, op="eq", value=value)):
                raise RecordConflict(f"{column!r} is now {row.fields.get(column)!r}, not {value!r}")
        row.fields.update(fields)
        if marker is not None:
            row.marker = marker.model_copy(
                update={"id": marker.id or row.marker.id or uuid.uuid4().hex}
            )
        self.writes.append((table, dict(fields)))
        return self._record(table, index, row, ref.key_column)

    async def append(
        self,
        ctx: ExecutionContext,
        location: Mapping[str, Any],
        fields: Mapping[str, Any],
        *,
        key_column: str | None = None,
    ) -> Record:
        table = _table(location)
        rows = self._tables.setdefault(table, [])
        row = _Row(dict(fields), RecordMarker(id=uuid.uuid4().hex))
        rows.append(row)
        self.writes.append((table, dict(fields)))
        return self._record(table, len(rows) - 1, row, key_column)
