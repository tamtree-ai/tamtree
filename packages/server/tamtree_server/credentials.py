"""§17.8 `EnvelopeEncryptionProvider` — the v1 default `CredentialProvider`.

Absorbs the P4.1 interim ``crypto.py`` module: same ``workspace_keys`` /
``credentials`` tables and blob layout, registered as ``envelope`` via
``tamtree.credential_providers`` at boot (``configure`` must run first).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk.groups import GROUP_CREDENTIAL_PROVIDERS
from tamtree_sdk.http_client import SafeHttpClient
from tamtree_sdk.ids import uuid7

from tamtree_server.credential_types import CREDENTIAL_TYPES
from tamtree_server.crypto import EnvelopeCrypto

if TYPE_CHECKING:
    from tamtree_sdk.registry import PluginRegistry

__all__ = [
    "EnvelopeEncryptionProvider",
    "configure",
    "credential_auth_headers",
    "register",
]

_engine: AsyncEngine | None = None
_crypto: EnvelopeCrypto | None = None


def configure(*, engine: AsyncEngine, crypto: EnvelopeCrypto) -> None:
    """Called from API/worker boot before ``registry.discover()``."""
    global _engine, _crypto
    _engine = engine
    _crypto = crypto


def register(registry: PluginRegistry) -> None:
    if _engine is None or _crypto is None:
        return
    registry.register(
        GROUP_CREDENTIAL_PROVIDERS,
        "envelope",
        EnvelopeEncryptionProvider(_engine, _crypto),
        plugin="tamtree-server",
    )


class EnvelopeEncryptionProvider:
    """Postgres-backed envelope encryption (§7, §17.8)."""

    name = "envelope"

    def __init__(self, engine: AsyncEngine, crypto: EnvelopeCrypto) -> None:
        self._engine = engine
        self._crypto = crypto

    async def get(
        self, workspace_id: str, credential_id: str, *, run_id: str | None = None
    ) -> dict[str, str]:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT type, data_enc FROM credentials"
                        " WHERE id = :id AND workspace_id = :ws"
                    ),
                    {"id": credential_id, "ws": workspace_id},
                )
            ).first()
            if row is None:
                raise KeyError(f"credential {credential_id!r} not found")
            plaintext = await self._crypto.decrypt(conn, workspace_id, row.data_enc)
            # SEC-H1: every decrypt leaves an access row, keyed by run when
            # the fetch happens on a run's behalf (node ctx.credential()).
            # Same transaction as the read — an unauditable access fails.
            metadata: dict[str, str] = {"type": str(row.type)}
            if run_id is not None:
                metadata["run_id"] = run_id
            await conn.execute(
                text(
                    "INSERT INTO audit_log (workspace_id, actor_role, action,"
                    " target_type, target_id, outcome, metadata)"
                    " VALUES (:ws, 'system', 'credential.access', 'credential',"
                    " :target, 'success', CAST(:metadata AS jsonb))"
                ),
                {"ws": workspace_id, "target": credential_id, "metadata": json.dumps(metadata)},
            )
        try:
            parsed = json.loads(plaintext)
        except json.JSONDecodeError as error:
            raise ValueError("credential payload is not valid JSON") from error
        if not isinstance(parsed, dict):
            raise ValueError("credential payload must be a JSON object")
        data = {str(key): str(value) for key, value in parsed.items()}
        if row.type == "oauth2":
            from tamtree_server.oauth import maybe_refresh_oauth_tokens
            from tamtree_server.settings import Settings

            settings = Settings()
            refreshed = await maybe_refresh_oauth_tokens(
                data, block_private=settings.egress_block_private_effective()
            )
            if refreshed != data:
                await self.put(workspace_id, credential_id, refreshed)
                return refreshed
        return data

    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None:
        blob = json.dumps(data, separators=(",", ":"))
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            data_enc = await self._crypto.encrypt(conn, workspace_id, blob)
            updated = await conn.execute(
                text(
                    "UPDATE credentials SET data_enc = :data, updated_at = now()"
                    " WHERE id = :id AND workspace_id = :ws"
                ),
                {"data": data_enc, "id": credential_id, "ws": workspace_id},
            )
            if updated.rowcount:
                return
            raise KeyError(f"credential {credential_id!r} not found")

    async def delete(self, workspace_id: str, credential_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            result = await conn.execute(
                text("DELETE FROM credentials WHERE id = :id AND workspace_id = :ws"),
                {"id": credential_id, "ws": workspace_id},
            )
            if not result.rowcount:
                raise KeyError(f"credential {credential_id!r} not found")

    async def create(
        self,
        conn: AsyncConnection,
        workspace_id: str,
        *,
        name: str,
        type_: str,
        data: dict[str, str],
    ) -> str:
        credential_id = str(uuid7())
        data_enc = await self._crypto.encrypt(
            conn, workspace_id, json.dumps(data, separators=(",", ":"))
        )
        await conn.execute(
            text(
                "INSERT INTO credentials (id, workspace_id, name, type, data_enc)"
                " VALUES (:id, :ws, :name, :type, :data)"
            ),
            {
                "id": credential_id,
                "ws": workspace_id,
                "name": name,
                "type": type_,
                "data": data_enc,
            },
        )
        return credential_id


def credential_auth_headers(type_: str, data: dict[str, str]) -> dict[str, str]:
    """The outbound HTTP auth header(s) a credential contributes to a request.
    Empty for a public/unknown credential or an OAuth credential that has not
    completed its flow yet (no access token). Single source of truth for auth
    headers across `test_connection`, the MCP client, and connectors."""
    if type_ == "bearer":
        token = data.get("token", "").strip()
        return {"Authorization": f"Bearer {token}"} if token else {}
    if type_ == "basic_auth":
        import base64

        raw = f"{data.get('username', '')}:{data.get('password', '')}".encode()
        return {"Authorization": f"Basic {base64.b64encode(raw).decode()}"}
    if type_ == "api_key":
        header = data.get("header_name") or "Authorization"
        return {header: data.get("api_key", "")}
    if type_ == "oauth2":
        token = data.get("access_token", "").strip()
        return {"Authorization": f"Bearer {token}"} if token else {}
    return {}


async def test_connection(
    *,
    type_: str,
    data: dict[str, str],
    block_private: bool,
) -> tuple[bool, str, int]:
    """Best-effort probe for `/api/credentials/{id}/test` (P5.2)."""
    import time

    spec = CREDENTIAL_TYPES.get(type_)
    if spec is None:
        return False, f"unknown credential type {type_!r}", 0
    test_url = spec.test_url_field and data.get(spec.test_url_field, "").strip()
    if not test_url:
        required = [field.name for field in spec.fields if field.required and field.secret]
        if all(data.get(name) for name in required):
            return True, "stored — add a test URL to probe live connectivity", 0
        return False, "required secret fields are missing", 0
    if type_ == "oauth2" and not data.get("access_token", "").strip():
        return False, "not connected — complete the OAuth flow first", 0
    headers = credential_auth_headers(type_, data)
    started = time.monotonic()
    client = SafeHttpClient(block_private=block_private)
    try:
        response = await client.get(test_url, headers=headers)
        latency_ms = int((time.monotonic() - started) * 1000)
        if response.status_code >= 400:
            return False, f"HTTP {response.status_code}", latency_ms
        return True, "connected", latency_ms
    except Exception as error:
        latency_ms = int((time.monotonic() - started) * 1000)
        return False, str(error), latency_ms
    finally:
        await client.aclose()
