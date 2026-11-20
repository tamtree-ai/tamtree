"""Opaque keyset cursors over `(timestamp, id)` (R13).

A list ordered by a timestamp pages on the timestamp *and* the row id, because
the timestamp alone is not unique. The cursor is the last row's pair,
base64-encoded so clients treat it as opaque. Lifted from `guardrails_api`
when the flows list became the second user.
"""

import base64
import binascii
import uuid
from datetime import datetime

from tamtree_server.api_errors import ApiError

__all__ = ["decode_cursor", "encode_cursor"]


def encode_cursor(stamp: datetime, row_id: str) -> str:
    return base64.urlsafe_b64encode(f"{stamp.isoformat()}|{row_id}".encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    """The `(timestamp, id)` a cursor names; 422 if it is not one."""
    try:
        stamp, _, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().partition("|")
        return datetime.fromisoformat(stamp), str(uuid.UUID(row_id))
    except (binascii.Error, UnicodeDecodeError, ValueError) as error:
        raise ApiError(422, "validation_error", "invalid cursor") from error
