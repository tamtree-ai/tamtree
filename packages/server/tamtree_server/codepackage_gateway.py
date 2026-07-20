"""`PgCodePackageGateway`: the server side of `CodePackageResolveWorkflow` (CN6).

Resolution is the **one** step in the Code-node package story that talks to a
registry (D-CN3). It turns a declared spec into a lockfile — exact version plus
the registry's own content hash for each package — and writes it back to
`code_package_sets`. Install (T3.2) then reproduces those exact bytes offline,
and execution never has network at all.

Two rules this module exists to enforce, both from MC-5:

- **Wheels only, for Python.** An sdist runs `setup.py` at *install* time, which
  would put arbitrary package code on the worker outside the sandbox. A package
  with no wheel for our platform is refused here, at resolve time, with a
  plain-language reason — not discovered halfway through an install.
- **A version is locked once.** A blank version means "newest at the moment you
  added it", resolved once and then recorded. Reruns install the recorded hash.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.models import CodePackageResolveResult
from tamtree_sdk.http_client import SafeHttpClient

__all__ = ["PgCodePackageGateway", "ResolutionError"]

PYPI_HOST = "pypi.org"
NPM_HOST = "registry.npmjs.org"

#: Registry egress only. Resolution runs in the worker, not the sandbox, but it
#: still gets the narrowest allowlist that does the job — a compromised registry
#: response should not become a pivot to anything else.
_REGISTRY_HOSTS = [PYPI_HOST, NPM_HOST]

_TIMEOUT_S = 20.0


class ResolutionError(Exception):
    """A package could not be locked. The message is shown to the flow author."""


class PgCodePackageGateway:
    """Postgres-backed `CodePackageGateway` (§20.2 rule 4: the registry client
    lives here, never in the engine)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def resolve(self, workspace_id: str, package_set_id: str) -> CodePackageResolveResult:
        row = await self._load(workspace_id, package_set_id)
        if row is None:
            # Deleted before the job ran — not an error, just nothing to do.
            return CodePackageResolveResult(package_set_id=package_set_id, skipped=True)
        language, spec = str(row["language"]), list(row["spec"])
        try:
            resolved = await self._resolve_all(language, spec)
        except ResolutionError as error:
            await self.mark_failed(workspace_id, package_set_id, error=str(error))
            return CodePackageResolveResult(package_set_id=package_set_id, status="failed")

        await self._write(
            workspace_id,
            package_set_id,
            status="ready",
            resolved=resolved,
            error=None,
        )
        return CodePackageResolveResult(
            package_set_id=package_set_id, status="ready", resolved=len(resolved)
        )

    async def mark_failed(self, workspace_id: str, package_set_id: str, *, error: str) -> None:
        await self._write(
            workspace_id, package_set_id, status="failed", resolved=None, error=error[:500]
        )

    # --- registry queries --------------------------------------------------

    async def _resolve_all(self, language: str, spec: list[Any]) -> list[dict[str, str]]:
        async with SafeHttpClient(egress_allowlist=_REGISTRY_HOSTS, timeout=_TIMEOUT_S) as client:
            resolved = []
            for entry in spec:
                name = str(entry["name"])
                version = entry.get("version")
                if language == "python":
                    resolved.append(await self._resolve_pypi(client, name, version))
                else:
                    resolved.append(await self._resolve_npm(client, name, version))
            return resolved

    async def _resolve_pypi(
        self, client: SafeHttpClient, name: str, version: str | None
    ) -> dict[str, str]:
        url = (
            f"https://{PYPI_HOST}/pypi/{name}/json"
            if version is None
            else f"https://{PYPI_HOST}/pypi/{name}/{version}/json"
        )
        payload = await self._get_json(client, url, name)
        info = payload.get("info") or {}
        locked = str(info.get("version") or version or "")
        if not locked:
            raise ResolutionError(f"{name}: couldn't work out which version to use")

        files = payload.get("urls") or []
        # Wheels only (MC-5): an sdist would execute setup.py at install time.
        wheel = next((f for f in files if f.get("packagetype") == "bdist_wheel"), None)
        if wheel is None:
            raise ResolutionError(
                f"{name} {locked} has no pre-built wheel, so it can't be used here — "
                "packages that need compiling aren't supported"
            )
        digest = (wheel.get("digests") or {}).get("sha256")
        if not digest:
            raise ResolutionError(f"{name} {locked}: the registry didn't publish a checksum")
        return {"name": name, "version": locked, "hash": f"sha256:{digest}"}

    async def _resolve_npm(
        self, client: SafeHttpClient, name: str, version: str | None
    ) -> dict[str, str]:
        url = f"https://{NPM_HOST}/{name}/{version or 'latest'}"
        payload = await self._get_json(client, url, name)
        locked = str(payload.get("version") or "")
        if not locked:
            raise ResolutionError(f"{name}: couldn't work out which version to use")
        dist = payload.get("dist") or {}
        integrity = dist.get("integrity") or dist.get("shasum")
        if not integrity:
            raise ResolutionError(f"{name} {locked}: the registry didn't publish a checksum")
        return {"name": name, "version": locked, "hash": str(integrity)}

    async def _get_json(self, client: SafeHttpClient, url: str, name: str) -> dict[str, Any]:
        try:
            response = await client.request("GET", url)
        except Exception as error:  # network, DNS, egress refusal
            raise ResolutionError(f"{name}: couldn't reach the package registry") from error
        if response.status_code == 404:
            # By far the most common failure, and the one most likely to be a
            # typo — say so rather than reporting a bare 404.
            raise ResolutionError(f"{name}: no such package (or no such version)")
        if response.status_code >= 400:
            raise ResolutionError(f"{name}: the package registry returned an error")
        try:
            payload = response.json()
        except ValueError as error:
            raise ResolutionError(
                f"{name}: the package registry sent something unreadable"
            ) from error
        if not isinstance(payload, dict):
            raise ResolutionError(f"{name}: the package registry sent something unreadable")
        return payload

    # --- persistence -------------------------------------------------------

    async def _load(self, workspace_id: str, package_set_id: str) -> dict[str, Any] | None:
        async with self._engine.begin() as conn:
            await _scope(conn, workspace_id)
            row = (
                await conn.execute(
                    text("SELECT language, spec FROM code_package_sets WHERE id = :id"),
                    {"id": package_set_id},
                )
            ).first()
        return None if row is None else {"language": row.language, "spec": row.spec}

    async def _write(
        self,
        workspace_id: str,
        package_set_id: str,
        *,
        status: str,
        resolved: list[dict[str, str]] | None,
        error: str | None,
    ) -> None:
        async with self._engine.begin() as conn:
            await _scope(conn, workspace_id)
            await conn.execute(
                text(
                    "UPDATE code_package_sets SET status = :status,"
                    " resolved = CAST(:resolved AS jsonb), error = :error, updated_at = now()"
                    " WHERE id = :id"
                ),
                {
                    "id": package_set_id,
                    "status": status,
                    "resolved": None if resolved is None else json.dumps(resolved),
                    "error": error,
                },
            )


async def _scope(conn: Any, workspace_id: str) -> None:
    """RLS scope for the worker's own connection — the set belongs to a tenant
    even though the worker is not acting as one."""
    await conn.execute(
        text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
    )
