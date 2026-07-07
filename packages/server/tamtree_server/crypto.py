"""P4.1 interim credential crypto (§7): a minimal envelope —
`TAMTREE_ROOT_KEY` wraps per-workspace data-encryption keys (DEKs) in the
0001 `workspace_keys` table; credential payloads are AES-256-GCM under the
workspace's active DEK (newest active row seals; decrypt tries every row).

Deliberately the same shape P5.2 formalizes into
`EnvelopeEncryptionProvider` — P5.2 should absorb this module, not replace
it: same table (`root_key_version`/`active` are its rotation seams, pinned
to version 1 / always-active here), same blob layout, so nothing needs
re-encrypting.

Blob layout (both the wrapped DEK and `credentials.data_enc`):
``version byte 0x01 || 12-byte GCM nonce || ciphertext+tag``.
"""

import logging
import secrets
from hashlib import sha256

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tamtree_server.settings import Settings

__all__ = ["EnvelopeCrypto", "resolve_root_key"]

logger = logging.getLogger("tamtree.crypto")

_VERSION = b"\x01"
_NONCE_BYTES = 12
MIN_ROOT_KEY_CHARS = 32


def resolve_root_key(settings: Settings) -> bytes:
    """SEC-A3-shaped boot rule: prod refuses to start without a strong root
    key; dev auto-generates an ephemeral one with a loud warning (stored
    credentials will not decrypt after a restart)."""
    key = settings.root_key
    if key and len(key) >= MIN_ROOT_KEY_CHARS:
        return sha256(key.encode()).digest()
    if settings.env == "prod":
        raise RuntimeError(
            f"TAMTREE_ROOT_KEY must be set to at least {MIN_ROOT_KEY_CHARS}"
            " characters in TAMTREE_ENV=prod (§7)"
        )
    if key:
        logger.warning(
            "TAMTREE_ROOT_KEY is shorter than %s characters — generating an ephemeral one",
            MIN_ROOT_KEY_CHARS,
        )
    else:
        logger.warning("TAMTREE_ROOT_KEY is unset — stored credentials will not survive a restart")
    return sha256(secrets.token_bytes(48)).digest()


def _seal(key: bytes, plaintext: bytes) -> bytes:
    nonce = secrets.token_bytes(_NONCE_BYTES)
    return _VERSION + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def _open(key: bytes, blob: bytes) -> bytes:
    if not blob.startswith(_VERSION):
        raise ValueError("unknown credential blob version")
    nonce = blob[1 : 1 + _NONCE_BYTES]
    return AESGCM(key).decrypt(nonce, blob[1 + _NONCE_BYTES :], None)


class EnvelopeCrypto:
    """Envelope encryption against one root key. Callers pass a connection
    that already carries the workspace's RLS context (`app.workspace_id`) —
    the `workspace_keys` policy scopes reads to it."""

    def __init__(self, root_key: bytes) -> None:
        if len(root_key) != 32:
            raise ValueError("root key must be 32 bytes (use resolve_root_key)")
        self._root_key = root_key
        self._deks: dict[str, bytes] = {}

    async def _dek(self, conn: AsyncConnection, workspace_id: str) -> bytes:
        """Return the newest active DEK for sealing new payloads."""
        dek = self._deks.get(workspace_id)
        if dek is not None:
            return dek
        select = text(
            "SELECT dek_wrapped FROM workspace_keys"
            " WHERE workspace_id = :ws AND active"
            " ORDER BY created_at, id LIMIT 1"
        )
        row = (await conn.execute(select, {"ws": workspace_id})).first()
        if row is None:
            await conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended('workspace_keys:' || :ws, 0))"),
                {"ws": workspace_id},
            )
            row = (await conn.execute(select, {"ws": workspace_id})).first()
        if row is None:
            await conn.execute(
                text(
                    "INSERT INTO workspace_keys (workspace_id, dek_wrapped, root_key_version)"
                    " VALUES (:ws, :dek, 1)"
                ),
                {"ws": workspace_id, "dek": _seal(self._root_key, secrets.token_bytes(32))},
            )
            row = (await conn.execute(select, {"ws": workspace_id})).one()
        dek = _open(self._root_key, bytes(row.dek_wrapped))
        self._deks[workspace_id] = dek
        return dek

    async def _all_deks(self, conn: AsyncConnection, workspace_id: str) -> list[bytes]:
        """Every workspace DEK, newest first — decrypt tries each until one opens."""
        select = text(
            "SELECT dek_wrapped FROM workspace_keys"
            " WHERE workspace_id = :ws"
            " ORDER BY created_at DESC, id DESC"
        )
        rows = (await conn.execute(select, {"ws": workspace_id})).all()
        if not rows:
            return [await self._dek(conn, workspace_id)]
        deks: list[bytes] = []
        for row in rows:
            try:
                deks.append(_open(self._root_key, bytes(row.dek_wrapped)))
            except (ValueError, InvalidTag):
                continue
        if not deks:
            return [await self._dek(conn, workspace_id)]
        return deks

    async def encrypt(self, conn: AsyncConnection, workspace_id: str, plaintext: str) -> bytes:
        return _seal(await self._dek(conn, workspace_id), plaintext.encode())

    async def decrypt(self, conn: AsyncConnection, workspace_id: str, blob: bytes) -> str:
        last_error: Exception | None = None
        for dek in await self._all_deks(conn, workspace_id):
            try:
                return _open(dek, bytes(blob)).decode()
            except (InvalidTag, ValueError) as error:
                last_error = error
                continue
        if last_error is not None:
            raise last_error
        raise ValueError("no workspace DEK available for decryption")
