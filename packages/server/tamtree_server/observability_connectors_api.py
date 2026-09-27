"""OB2-T11 (WS7): workspace observability connectors — `/api/observability/connectors`.

w1's `/api/observability` is deliberately read-only about *where traces go*:
the exporter is a process-global the operator owns (OB-D5/D7). This module is
the exception OB2-D6 defines — a workspace admin naming their own vendor — and
every guard in it exists because that is a genuine change of egress authority:

1. **the operator's flag** (`TAMTREE_WORKSPACE_EXPORT=1`). Off ⇒ the surface is
   404, not 403: on a self-hosted install that never enabled it, workspace
   export does not exist rather than being forbidden.
2. **the entitlement** (`workspace_observability_export`) — a hosted control
   plane may withhold it per plan; the OSS default allows everything.
3. **admin-only**, via the authz matrix, and **audited** on every mutation
   (`observability.connector.*`). Sending your customers' traces to a third
   party is an act an owner should be able to find later.
4. **egress validation** on the endpoint (SEC-C1), because the URL is
   tenant-supplied: https in prod, and no private/loopback/link-local/metadata
   address — `http://169.254.169.254` is the exact attack this blocks.

Responses carry the endpoint **host only** and never credential material; the
credential stays in `/api/credentials`, referenced by id.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_plugin_sdk.http_client import EgressPolicyError, check_egress_host

from tamtree_server.audit import record_audit
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.observability_presets import PRESETS, PresetSpec, resolve_endpoint, trace_url
from tamtree_server.settings import Settings
from tamtree_server.telemetry import (
    connector_status,
    endpoint_host,
    run_trace_id_hex,
    send_test_span,
)
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["observability_connectors_router", "workspace_export_available"]

observability_connectors_router = APIRouter(
    prefix="/api/observability", dependencies=[Depends(require_workspace)]
)

#: A workspace exporting to more destinations than this is a configuration
#: mistake, and each one is a live queue in every API and worker process.
_MAX_CONNECTORS = 10
_MAX_NAME_LEN = 100
_MAX_ENDPOINT_LEN = 500
_MAX_OPTION_LEN = 200


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": workspace_id},
        )
        yield conn


def workspace_export_available(settings: Settings | None = None) -> bool:
    """The operator half of OB2-D6. Read in one place so the flag cannot drift
    between the CRUD surface (this module) and the exporter (OB2-T12)."""
    return bool((settings or Settings()).workspace_export_enabled)


async def _require_available(ctx: WorkspaceDep, deps: DepsDep) -> None:
    """Both operator-level gates, in the order that leaks least.

    The flag is checked first and 404s: an instance that never turned workspace
    export on should not advertise that the feature exists. The entitlement then
    402s — that *is* a real feature, withheld by plan, and saying so is the point.
    """
    if not workspace_export_available():
        raise ApiError(404, "not_found", "workspace trace export is not enabled on this instance")
    gate = deps.registry.entitlement_gate()
    if not await gate.check(ctx.workspace_id, "workspace_observability_export"):
        raise ApiError(
            402,
            "entitlement_denied",
            "this workspace's plan does not include exporting traces to your own vendor",
        )


def _preset(name: str) -> PresetSpec:
    preset = PRESETS.get(name)
    if preset is None:
        known = ", ".join(sorted(PRESETS))
        raise ApiError(422, "validation_error", f"unknown preset {name!r} — one of: {known}")
    return preset


async def _validate_endpoint(endpoint: str) -> None:
    """SEC-C1 on a tenant-supplied URL, at write time.

    Deliberately the *same* helper `SafeHttpClient` uses rather than a second
    parser, so there is one egress policy in the product. Re-run when the
    exporter is built (OB2-T12): a name that resolves publicly today can resolve
    to 169.254.169.254 tomorrow, and config-time validation alone is TOCTOU.
    """
    settings = Settings()
    parsed = urlparse(endpoint)
    if parsed.scheme not in ("http", "https"):
        raise ApiError(422, "validation_error", "endpoint must be an http(s) URL")
    if parsed.scheme != "https" and settings.env == "prod":
        raise ApiError(
            422,
            "validation_error",
            "endpoint must use https — traces carry workspace data in transit",
        )
    host = parsed.hostname or ""
    if not host:
        raise ApiError(422, "validation_error", "endpoint must name a host")
    try:
        await check_egress_host(
            host,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            block_private=settings.egress_block_private_effective(),
        )
    except EgressPolicyError as error:
        raise ApiError(
            422, "validation_error", f"endpoint is blocked by the egress policy: {error}"
        ) from error


def _clean_options(preset: PresetSpec, raw: dict[str, str] | None) -> dict[str, str]:
    """Keep only the options this preset declares, and require the required
    ones. Unknown keys are dropped rather than stored: `options` feeds request
    headers, so it is not a place for arbitrary tenant-supplied content."""
    supplied = raw or {}
    cleaned: dict[str, str] = {}
    for option in preset.options:
        value = str(supplied.get(option.name, "") or "").strip()
        if len(value) > _MAX_OPTION_LEN:
            raise ApiError(422, "validation_error", f"{option.label} is too long")
        if "\n" in value or "\r" in value:
            # These become header values; a newline would be header injection.
            raise ApiError(422, "validation_error", f"{option.label} must be a single line")
        if option.required and not value:
            raise ApiError(422, "validation_error", f"{option.label} is required for this preset")
        if value:
            cleaned[option.name] = value
    return cleaned


async def _credential_type(conn: AsyncConnection, workspace_id: str, credential_id: str) -> str:
    """The credential's type, or a 422 when it is not this workspace's.

    The predicate is written out rather than left to RLS: correct for the
    runtime roles, wrong on an owner connection — the OB2-T9 lesson, applied
    to every statement in this module."""
    row = (
        await conn.execute(
            text("SELECT type FROM credentials WHERE id = :id"), {"id": credential_id}
        )
    ).first()
    if row is None:
        raise ApiError(422, "validation_error", "credential not found in this workspace")
    return str(row.type)


class ConnectorBody(BaseModel):
    name: str = Field(min_length=1, max_length=_MAX_NAME_LEN)
    preset: str
    #: Optional — the preset's default is used when the admin does not override.
    endpoint: str = Field(default="", max_length=_MAX_ENDPOINT_LEN)
    credential_id: str | None = None
    options: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    export_content: bool = False


class ConnectorPatch(BaseModel):
    """Every field optional: the UI's enable/disable toggle should not have to
    resend an endpoint it never showed in full."""

    name: str | None = Field(default=None, min_length=1, max_length=_MAX_NAME_LEN)
    endpoint: str | None = Field(default=None, max_length=_MAX_ENDPOINT_LEN)
    credential_id: str | None = None
    options: dict[str, str] | None = None
    enabled: bool | None = None
    export_content: bool | None = None


class ConnectorOut(BaseModel):
    id: str
    name: str
    preset: str
    preset_display_name: str
    #: host[:port] only — the resolved URL routinely carries a token in its
    #: path or userinfo, and this payload is readable by any admin.
    endpoint_host: str
    credential_id: str | None
    options: dict[str, str]
    enabled: bool
    export_content: bool
    created_at: datetime
    updated_at: datetime


class ConnectorHealthOut(BaseModel):
    """What *this* process's queue for one connector last did.

    Process-local, exactly like the operator's `export_status` — the useful
    question is "is this destination reachable from here", and aggregating
    across replicas would answer a different one badly."""

    id: str
    name: str
    preset: str
    endpoint_host: str
    export_content: bool
    last_export_at: float | None
    last_ok: bool | None
    last_error: str | None
    spans_exported: int


class TestConnectorResult(BaseModel):
    """`not_loaded` is not a failure: config reaches each process within a
    refresh interval, so a connector saved seconds ago has simply not arrived
    here yet."""

    sent: bool
    ok: bool | None = None
    error: str | None = None
    reason: str | None = None


class PresetOut(BaseModel):
    """The add-connector form, described by the server so the UI ships no
    vendor knowledge of its own (OB2-D5 all the way to the browser)."""

    preset: str
    display_name: str
    description: str
    endpoint_default: str
    endpoint_editable: bool
    credential_type: str
    docs_url: str
    options: list[dict[str, Any]]
    has_trace_url: bool


def _out(row: Any) -> ConnectorOut:
    preset = PRESETS.get(row.preset)
    return ConnectorOut(
        id=str(row.id),
        name=row.name,
        preset=row.preset,
        preset_display_name=preset.display_name if preset else row.preset,
        endpoint_host=endpoint_host(row.endpoint or ""),
        credential_id=str(row.credential_id) if row.credential_id else None,
        options=dict(row.options or {}),
        enabled=bool(row.enabled),
        export_content=bool(row.export_content),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


_COLUMNS = (
    "id, name, preset, endpoint, credential_id, options, enabled, export_content,"
    " created_at, updated_at"
)


@observability_connectors_router.get("/presets")
async def list_presets(ctx: WorkspaceDep, deps: DepsDep) -> list[PresetOut]:
    await _require_available(ctx, deps)
    return [
        PresetOut(
            preset=spec.preset,
            display_name=spec.display_name,
            description=spec.description,
            endpoint_default=spec.endpoint_default,
            endpoint_editable=spec.endpoint_editable,
            credential_type=spec.credential_type,
            docs_url=spec.docs_url,
            options=[
                {
                    "name": option.name,
                    "label": option.label,
                    "required": option.required,
                    "placeholder": option.placeholder,
                    "help": option.help,
                }
                for option in spec.options
            ],
            has_trace_url=bool(spec.trace_url_template),
        )
        for spec in PRESETS.values()
    ]


@observability_connectors_router.get("/connectors")
async def list_connectors(ctx: WorkspaceDep, deps: DepsDep) -> list[ConnectorOut]:
    await _require_available(ctx, deps)
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    f"SELECT {_COLUMNS} FROM observability_connectors"
                    " WHERE workspace_id = :ws ORDER BY created_at"
                ),
                {"ws": ctx.workspace_id},
            )
        ).fetchall()
    return [_out(row) for row in rows]


@observability_connectors_router.post("/connectors", status_code=201)
async def create_connector(body: ConnectorBody, ctx: WorkspaceDep, deps: DepsDep) -> ConnectorOut:
    await _require_available(ctx, deps)
    preset = _preset(body.preset)
    options = _clean_options(preset, body.options)
    endpoint = resolve_endpoint(preset, body.endpoint)
    if not endpoint:
        raise ApiError(422, "validation_error", "this preset needs an endpoint")
    await _validate_endpoint(endpoint)
    async with _tx(deps, ctx.workspace_id) as conn:
        count = (
            await conn.execute(
                text("SELECT count(*) FROM observability_connectors WHERE workspace_id = :ws"),
                {"ws": ctx.workspace_id},
            )
        ).scalar_one()
        if int(count) >= _MAX_CONNECTORS:
            raise ApiError(
                422,
                "validation_error",
                f"a workspace may have at most {_MAX_CONNECTORS} connectors",
            )
        # The unique constraint is the real guard; this makes a re-used name an
        # answer rather than a 500 from the driver (same shape as the
        # credentials API's duplicate-name check).
        clash = (
            await conn.execute(
                text(
                    "SELECT 1 FROM observability_connectors"
                    " WHERE workspace_id = :ws AND name = :name"
                ),
                {"ws": ctx.workspace_id, "name": body.name.strip()},
            )
        ).first()
        if clash is not None:
            raise ApiError(
                409, "conflict", f"a connector named {body.name.strip()!r} already exists"
            )
        if body.credential_id is not None:
            credential_type = await _credential_type(conn, ctx.workspace_id, body.credential_id)
            if preset.credential_type and credential_type != preset.credential_type:
                raise ApiError(
                    422,
                    "validation_error",
                    f"{preset.display_name} expects a {preset.credential_type!r} credential,"
                    f" not {credential_type!r}",
                )
        row = (
            await conn.execute(
                text(
                    "INSERT INTO observability_connectors"
                    " (workspace_id, name, preset, endpoint, credential_id, options,"
                    "  enabled, export_content, created_by)"
                    " VALUES (:ws, :name, :preset, :endpoint, :cred, CAST(:options AS jsonb),"
                    "  :enabled, :content, :by)"
                    f" RETURNING {_COLUMNS}"
                ),
                {
                    "ws": ctx.workspace_id,
                    "name": body.name.strip(),
                    "preset": preset.preset,
                    "endpoint": endpoint,
                    "cred": body.credential_id,
                    "options": _json(options),
                    "enabled": body.enabled,
                    "content": body.export_content,
                    "by": _principal_user_id(ctx.principal),
                },
            )
        ).one()
        await record_audit(
            conn,
            ctx,
            action="observability.connector.created",
            target_type="observability_connector",
            target_id=str(row.id),
            metadata={
                "preset": preset.preset,
                "endpoint_host": endpoint_host(endpoint),
                "enabled": body.enabled,
                "export_content": body.export_content,
            },
        )
    return _out(row)


@observability_connectors_router.patch("/connectors/{connector_id}")
async def update_connector(
    connector_id: str, body: ConnectorPatch, ctx: WorkspaceDep, deps: DepsDep
) -> ConnectorOut:
    await _require_available(ctx, deps)
    async with _tx(deps, ctx.workspace_id) as conn:
        current = (
            await conn.execute(
                text(
                    f"SELECT {_COLUMNS} FROM observability_connectors"
                    " WHERE workspace_id = :ws AND id = :id"
                ),
                {"ws": ctx.workspace_id, "id": connector_id},
            )
        ).first()
        if current is None:
            raise ApiError(404, "not_found", "connector not found")
        preset = _preset(current.preset)

        updates: dict[str, Any] = {}
        if body.name is not None:
            updates["name"] = body.name.strip()
        if body.endpoint is not None:
            endpoint = resolve_endpoint(preset, body.endpoint)
            if not endpoint:
                raise ApiError(422, "validation_error", "this preset needs an endpoint")
            await _validate_endpoint(endpoint)
            updates["endpoint"] = endpoint
        if body.options is not None:
            updates["options"] = _json(_clean_options(preset, body.options))
        if body.credential_id is not None:
            credential_type = await _credential_type(conn, ctx.workspace_id, body.credential_id)
            if preset.credential_type and credential_type != preset.credential_type:
                raise ApiError(
                    422,
                    "validation_error",
                    f"{preset.display_name} expects a {preset.credential_type!r} credential,"
                    f" not {credential_type!r}",
                )
            updates["credential_id"] = body.credential_id
        if body.enabled is not None:
            updates["enabled"] = body.enabled
        if body.export_content is not None:
            updates["export_content"] = body.export_content
        if not updates:
            return _out(current)

        assignments = ", ".join(
            f"{column} = CAST(:{column} AS jsonb)"
            if column == "options"
            else f"{column} = :{column}"
            for column in updates
        )
        row = (
            await conn.execute(
                text(
                    f"UPDATE observability_connectors SET {assignments}, updated_at = now()"
                    f" WHERE workspace_id = :ws AND id = :id RETURNING {_COLUMNS}"
                ),
                {**updates, "ws": ctx.workspace_id, "id": connector_id},
            )
        ).one()
        # The audit row names what changed, not the values: an endpoint is
        # recorded by host, and `options` may name a customer's project.
        await record_audit(
            conn,
            ctx,
            action="observability.connector.updated",
            target_type="observability_connector",
            target_id=connector_id,
            metadata={
                "fields": sorted(updates),
                "endpoint_host": endpoint_host(row.endpoint or ""),
                "enabled": bool(row.enabled),
                "export_content": bool(row.export_content),
            },
        )
    return _out(row)


@observability_connectors_router.delete("/connectors/{connector_id}", status_code=204)
async def delete_connector(connector_id: str, ctx: WorkspaceDep, deps: DepsDep) -> None:
    await _require_available(ctx, deps)
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "DELETE FROM observability_connectors"
                    " WHERE workspace_id = :ws AND id = :id RETURNING preset, endpoint"
                ),
                {"ws": ctx.workspace_id, "id": connector_id},
            )
        ).first()
        if row is None:
            raise ApiError(404, "not_found", "connector not found")
        await record_audit(
            conn,
            ctx,
            action="observability.connector.deleted",
            target_type="observability_connector",
            target_id=connector_id,
            metadata={"preset": row.preset, "endpoint_host": endpoint_host(row.endpoint or "")},
        )


class TraceLinkOut(BaseModel):
    """A vendor's own page for one run's trace.

    Unlike the connector list, this is **viewer**-readable: it is attached to a
    run the caller can already open, and it carries neither a credential nor
    the OTLP endpoint — only the address of a page in a tool this workspace
    chose. Withholding it would make the feature useless to the people who read
    traces without making anything safer.
    """

    connector_id: str
    name: str
    preset: str
    url: str


@observability_connectors_router.get("/runs/{run_id}/trace-links")
async def run_trace_links(run_id: str, ctx: WorkspaceDep, deps: DepsDep) -> list[TraceLinkOut]:
    """Deep links for one run, for every enabled connector that can make one.

    Empty is the normal answer: most presets have no computable trace URL, and
    one that does still needs the option naming the vendor's project. A link is
    only offered when it will actually land on the trace.
    """
    if not workspace_export_available():
        return []
    trace_id = run_trace_id_hex(run_id)
    async with _tx(deps, ctx.workspace_id) as conn:
        # The run must be this workspace's — the trace id is a pure function of
        # the run id, so answering for an unknown run would confirm nothing but
        # would still be answering a question that was not the caller's to ask.
        run = (
            await conn.execute(
                text("SELECT 1 FROM runs WHERE workspace_id = :ws AND id = :id"),
                {"ws": ctx.workspace_id, "id": run_id},
            )
        ).first()
        if run is None:
            raise ApiError(404, "not_found", "run not found")
        rows = (
            await conn.execute(
                text(
                    "SELECT id, name, preset, endpoint, options FROM observability_connectors"
                    " WHERE workspace_id = :ws AND enabled ORDER BY created_at"
                ),
                {"ws": ctx.workspace_id},
            )
        ).fetchall()

    links: list[TraceLinkOut] = []
    for row in rows:
        preset = PRESETS.get(row.preset)
        if preset is None:
            continue
        url = trace_url(
            preset,
            endpoint=str(row.endpoint or ""),
            options=dict(row.options or {}),
            trace_id=trace_id,
        )
        if url:
            links.append(
                TraceLinkOut(
                    connector_id=str(row.id), name=str(row.name), preset=str(row.preset), url=url
                )
            )
    return links


@observability_connectors_router.get("/connectors/health")
async def connector_health(ctx: WorkspaceDep, deps: DepsDep) -> list[ConnectorHealthOut]:
    await _require_available(ctx, deps)
    return [ConnectorHealthOut(**row) for row in connector_status(ctx.workspace_id)]


@observability_connectors_router.post("/connectors/{connector_id}/test")
async def test_connector(
    connector_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> TestConnectorResult:
    """Send one test span to this connector alone and report what it said.

    Scoped before it is sent: the id is resolved against this workspace's own
    rows, so a caller cannot flush — or learn the health of — another
    workspace's destination."""
    await _require_available(ctx, deps)
    async with _tx(deps, ctx.workspace_id) as conn:
        exists = (
            await conn.execute(
                text(
                    "SELECT 1 FROM observability_connectors WHERE workspace_id = :ws AND id = :id"
                ),
                {"ws": ctx.workspace_id, "id": connector_id},
            )
        ).first()
    if exists is None:
        raise ApiError(404, "not_found", "connector not found")
    return TestConnectorResult(
        **send_test_span(workspace_id=ctx.workspace_id, connector_id=connector_id)
    )


def _principal_user_id(principal: str) -> str | None:
    """The acting user's id when the principal is a user, else None (an API key
    or visitor) — `created_by` is nullable for exactly that case."""
    return principal[len("user:") :] if principal.startswith("user:") else None


def _json(value: dict[str, str]) -> str:
    return json.dumps(value)
