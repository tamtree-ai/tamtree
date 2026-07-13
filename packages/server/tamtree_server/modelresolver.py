"""P4.2 worker-side model-profile source: the engine's `ModelResolver` seam
backed by `model_profiles` + `credentials` (§5, §7). The worker connects as
the engine/ai role — SELECT on both tables plus `workspace_keys` (migration
0006) — and decrypts the API key here so AI nodes receive a ready-to-use
profile dict and never touch the credential store themselves."""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tamtree_server.credential_types import aws_credential_params
from tamtree_server.crypto import EnvelopeCrypto

__all__ = ["PostgresModelResolver"]

_TIERS = ("fast", "balanced", "deep")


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
                        " c.data_enc, c.type AS credential_type"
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
            credential_params: dict[str, str] = {}
            if row.data_enc is not None:
                decrypted = await self._crypto.decrypt(conn, workspace_id, row.data_enc)
                if row.credential_type == "aws_sigv4":
                    # AWS keys ride in `credential_params` (merged into the
                    # LiteLLM call), not as a bearer `api_key`. Reserved
                    # AssumeRole fields are dropped here — ignored in v1.
                    credential_params = aws_credential_params(json.loads(decrypted))
                else:
                    api_key = decrypted
        return {
            "id": str(row.id),
            "name": row.name,
            "provider": row.provider,
            "model": row.model,
            "params": row.params or {},
            "api_key": api_key,
            "credential_params": credential_params,
            "is_default": row.is_default,
        }

    async def resolve_route(
        self,
        workspace_id: str,
        *,
        tier: str | None = None,
        profile_name: str | None = None,
    ) -> list[dict[str, Any]]:
        """P6.6: the ordered model-profile candidates for one model call.

        Precedence: an explicit `profile_name` pins a single profile (a
        cascade of length one — an explicit override never routes); otherwise
        a `tier` resolves to its routing rule's ordered profile list (names
        that no longer resolve are skipped); if neither yields a candidate,
        the workspace default is the sole candidate. Each dict is a resolved
        profile (credential decrypted) — the shape `resolve_profile` returns.
        The list is empty only when an explicit pin does not resolve (the
        caller turns that into an error, as it does for `resolve_profile`)."""
        if profile_name:
            profile = await self.resolve_profile(workspace_id, profile_name)
            return [profile] if profile is not None else []
        if tier in _TIERS:
            resolved: list[dict[str, Any]] = []
            for name in await self._route_profile_names(workspace_id, tier):
                profile = await self.resolve_profile(workspace_id, name)
                if profile is not None:
                    resolved.append(profile)
            if resolved:
                return resolved
        default = await self.resolve_profile(workspace_id, None)
        return [default] if default is not None else []

    async def _route_profile_names(self, workspace_id: str, tier: str) -> list[str]:
        async with self._db.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT profile_names FROM routing_rules"
                        " WHERE workspace_id = :ws AND tier = :tier"
                    ),
                    {"ws": workspace_id, "tier": tier},
                )
            ).first()
        if row is None or not row.profile_names:
            return []
        return [str(name) for name in row.profile_names]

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
