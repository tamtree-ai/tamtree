"""App-side ID generation (§10.1 conventions: PK `id uuid`, UUIDv7).

RFC 9562 UUIDv7: 48-bit big-endian unix-epoch milliseconds, then version,
12 random bits, variant, 62 random bits. Time-ordered IDs keep B-tree PK
inserts append-mostly, which matters for the high-churn run tables.
Stdlib `uuid.uuid7` arrives only in Python 3.14; this is the interim source
of truth for every Tamtree package (DB-side `gen_random_uuid()` defaults
remain as a fallback for rows created outside app code).
"""

import os
import time
import uuid

__all__ = ["uuid7"]

_UNIX_TS_MS_MASK = 0xFFFF_FFFF_FFFF
_RAND_A_MASK = 0x0FFF
_RAND_B_MASK = 0x3FFF_FFFF_FFFF_FFFF


def uuid7() -> uuid.UUID:
    """Return a new RFC 9562 UUIDv7 (time-ordered, cryptographically random tail)."""
    unix_ts_ms = (time.time_ns() // 1_000_000) & _UNIX_TS_MS_MASK
    rand_a = int.from_bytes(os.urandom(2)) & _RAND_A_MASK
    rand_b = int.from_bytes(os.urandom(8)) & _RAND_B_MASK
    value = (
        (unix_ts_ms << 80)
        | (0x7 << 76)  # version
        | (rand_a << 64)
        | (0b10 << 62)  # RFC 4122 variant
        | rand_b
    )
    return uuid.UUID(int=value)
