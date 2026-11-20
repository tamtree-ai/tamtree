"""Opaque keyset cursors over `(timestamp, id)` (R13).

A list ordered by a timestamp pages on the timestamp *and* the row id, because
the timestamp alone is not unique. The cursor is the last row's pair,
base64-encoded so clients treat it as opaque. Lifted from `guardrails_api`
when the flows list became the second user.
"""

import base64
import binascii
import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any

from fastapi import Query

from tamtree_server.api_errors import ApiError

__all__ = [
    "Keyset",
    "PageLimit",
    "decode_cursor",
    "decode_text_cursor",
    "encode_cursor",
    "encode_text_cursor",
    "keyset",
]


#: An opt-in page size for a list endpoint (R13): absent, the whole list.
PageLimit = Annotated[int | None, Query(ge=1, le=500)]


def encode_cursor(stamp: datetime, row_id: str) -> str:
    return base64.urlsafe_b64encode(f"{stamp.isoformat()}|{row_id}".encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    """The `(timestamp, id)` a cursor names; 422 if it is not one."""
    try:
        stamp, _, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().partition("|")
        return datetime.fromisoformat(stamp), str(uuid.UUID(row_id))
    except (binascii.Error, UnicodeDecodeError, ValueError) as error:
        raise ApiError(422, "validation_error", "invalid cursor") from error


def encode_text_cursor(key: str, row_id: str) -> str:
    """A cursor over `(text, id)`, for lists ordered by a name."""
    return base64.urlsafe_b64encode(json.dumps([key, row_id]).encode()).decode()


def decode_text_cursor(cursor: str) -> tuple[str, str]:
    """The `(text, id)` a text cursor names; 422 if it is not one."""
    try:
        key, row_id = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        if not isinstance(key, str):
            raise ValueError("cursor key is not text")
        return key, str(uuid.UUID(str(row_id)))
    except (binascii.Error, UnicodeDecodeError, ValueError, TypeError) as error:
        raise ApiError(422, "validation_error", "invalid cursor") from error


@dataclass(frozen=True)
class Keyset:
    """One list query's keyset paging (R13): append `where` to its filters and
    `order` after them, bind `params`, then `page` the rows it returns.

    Without `limit` the order is the same and every row comes back, so an
    endpoint can make paging opt-in without changing its unpaged answer."""

    key: str
    row_id: str
    descending: bool
    limit: int | None
    text_key: bool
    where: str
    order: str
    params: dict[str, Any]

    def page(
        self, rows: Sequence[Any], key_attr: str, id_attr: str = "id"
    ) -> tuple[list[Any], str | None]:
        """The rows to send and the cursor for the next page (`None` at the end)."""
        rows = list(rows)
        if self.limit is None or len(rows) <= self.limit:
            return rows, None
        rows = rows[: self.limit]
        last = rows[-1]
        key, row_id = getattr(last, key_attr), str(getattr(last, id_attr))
        if self.text_key:
            return rows, encode_text_cursor(key, row_id)
        return rows, encode_cursor(key, row_id)


def keyset(
    cursor: str | None,
    limit: int | None,
    *,
    key: str,
    row_id: str,
    descending: bool,
    text_key: bool = False,
) -> Keyset:
    """Paging over `ORDER BY key, row_id` (both SQL expressions), in one
    direction. `key` is a timestamp column unless `text_key`."""
    params: dict[str, Any] = {}
    where = ""
    if cursor is not None:
        at, after_id = decode_text_cursor(cursor) if text_key else decode_cursor(cursor)
        op = "<" if descending else ">"
        where = f" AND ({key}, {row_id}) {op} (:ks_key, CAST(:ks_id AS uuid))"
        params.update(ks_key=at, ks_id=after_id)
    direction = "DESC" if descending else "ASC"
    order = f" ORDER BY {key} {direction}, {row_id} {direction}"
    if limit is not None:
        order += " LIMIT :ks_limit"
        params["ks_limit"] = limit + 1  # one extra row says whether there is more
    return Keyset(key, row_id, descending, limit, text_key, where, order, params)
