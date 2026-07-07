"""P4.2 worker-side model-profile source: the engine's `ModelResolver` seam
backed by `model_profiles` + `credentials` (§5, §7). The worker connects as
the engine/ai role — SELECT on both tables plus `workspace_keys` (migration
0006) — and decrypts the API key here so AI nodes receive a ready-to-use
profile dict and never touch the credential store themselves."""

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tamtree_server.crypto import EnvelopeCrypto

__all__ = ["PostgresModelResolver"]


class PostgresModelResolver:
    def __init__(self, db: AsyncEngine, crypto: EnvelopeCrypto) -> None:
        self._db = db
        self._crypto = crypto

    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        where = "p.name = :name" if name is not None else "p.is_default"
        async with self._db.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT p.id, p.name, p.provider, p.model, p.params, p.is_default,"
                        " c.data_enc"
                        " FROM model_profiles p"
                        " LEFT JOIN credentials c ON c.id = p.credential_id"
                        f" WHERE p.workspace_id = :ws AND {where}"
                        " ORDER BY p.created_at, p.id LIMIT 1"
                    ),
                    {"ws": workspace_id, "name": name},
                )
            ).first()
            if row is None:
                return None
            api_key = None
            if row.data_enc is not None:
                api_key = await self._crypto.decrypt(conn, workspace_id, row.data_enc)
        return {
            "id": str(row.id),
            "name": row.name,
            "provider": row.provider,
            "model": row.model,
            "params": row.params or {},
            "api_key": api_key,
            "is_default": row.is_default,
        }

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        """P4.9: the global price book (§10.2 — `model_pricing` has no
        workspace scope). None when the model is unpriced."""
        if not provider or not model:
            return None
        async with self._db.begin() as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT input_per_1k, output_per_1k FROM model_pricing"
                        " WHERE provider = :provider AND model = :model LIMIT 1"
                    ),
                    {"provider": provider, "model": model},
                )
            ).first()
        if row is None:
            return None
        return {"input_per_1k": row.input_per_1k, "output_per_1k": row.output_per_1k}
