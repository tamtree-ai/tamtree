"""P4.8 skills CRUD (`/api/skills`) — versioned SKILL.md modules with scan (WS3, D6)."""

import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Protocol

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_ai.skillmd import SkillMarkdownError, parse_skill_markdown
from tamtree_ai.skillscan import ScanResult, scan_skill_markdown
from tamtree_sdk.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.skill_provenance import (
    CLIENT_SOURCE_KINDS,
    SourceKind,
    frontmatter_version,
    redact_repo_url,
    relative_from_source_ref,
    repo_directory,
    upsert_source_ref,
)
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["skills_router"]

skills_router = APIRouter(prefix="/api/skills", dependencies=[Depends(require_workspace)])


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


class ScanFindingOut(BaseModel):
    rule: str
    detail: str
    #: `block` | `warn` | `info` (D-SK3). Defaults to `block` so findings stored
    #: before the severity tier existed read as what they were — they did
    #: quarantine. Only `block` affects `scan_status`.
    severity: str = "block"


class SkillCreate(BaseModel):
    content_md: str
    #: Where this content came from, for the provenance line in the UI (D-SK4).
    #: Only the client-declarable kinds — `git` and `template` are server-set,
    #: so a client can never forge a "from Git" trust cue (422 if it tries).
    origin: str = "inline"


class SkillUpdate(BaseModel):
    content_md: str


class SkillOut(BaseModel):
    id: str
    name: str
    description: str
    content_md: str
    version: int
    skill_version_id: str
    scan_status: str
    scan_findings: list[ScanFindingOut]
    created_at: datetime
    updated_at: datetime


class SkillPage(BaseModel):
    items: list[SkillOut]


class SkillRow(Protocol):
    id: object
    name: str
    description: str
    content_md: str
    version: int
    skill_version_id: str
    scan_status: str
    scan_findings: object
    created_at: datetime
    updated_at: datetime


def _parse_findings(raw: object) -> list[ScanFindingOut]:
    if raw is None:
        return []
    if isinstance(raw, str):
        parsed: Any = json.loads(raw)
    elif isinstance(raw, list):
        parsed = raw
    else:
        return []
    findings: list[ScanFindingOut] = []
    for item in parsed:
        if isinstance(item, Mapping):
            findings.append(
                ScanFindingOut(
                    rule=str(item["rule"]),
                    detail=str(item["detail"]),
                    severity=str(item.get("severity") or "block"),
                )
            )
    return findings


def _skill_out(row: SkillRow) -> SkillOut:
    return SkillOut(
        id=str(row.id),
        name=str(row.name),
        description=str(row.description or ""),
        content_md=str(row.content_md or ""),
        version=int(row.version),
        skill_version_id=str(row.skill_version_id or ""),
        scan_status=str(row.scan_status or "pending"),
        scan_findings=_parse_findings(row.scan_findings),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _parse_and_scan(content_md: str) -> tuple[Any, ScanResult]:
    try:
        parsed = parse_skill_markdown(content_md)
    except SkillMarkdownError as error:
        raise ApiError(422, "validation_error", str(error)) from error
    scan = scan_skill_markdown(content_md)
    return parsed, scan


async def _dispatch_skill_scan(deps: V1Deps, workspace_id: str, skill_version_id: str) -> None:
    """Fire `SkillScanWorkflow` on tamtree-system (P7.8). The inline scan on
    create/edit sets an interim verdict; this upgrades it asynchronously with
    the injection heuristic and can flip the version to quarantined. Best-effort:
    a dev/test boot without the system client leaves the interim verdict."""
    if deps.temporal_system is None:
        return
    from tamtree_engine import TQ_DEFAULT, SkillScanInput
    from tamtree_engine.workflows import SkillScanWorkflow

    await deps.temporal_system.start_workflow(
        SkillScanWorkflow.run,
        SkillScanInput(workspace_id=workspace_id, skill_version_id=skill_version_id),
        id=f"skill-scan-{skill_version_id}-{uuid7()}",
        task_queue=TQ_DEFAULT,
    )


@skills_router.get("")
async def list_skills(ctx: WorkspaceDep, deps: DepsDep) -> SkillPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT s.id, s.name, s.updated_at, s.created_at,"
                    " COALESCE(v.id::text, '') AS skill_version_id,"
                    " COALESCE(v.content_md, '') AS content_md,"
                    " COALESCE(v.description, '') AS description,"
                    " COALESCE(v.version, 0) AS version,"
                    " COALESCE(v.scan_status::text, 'pending') AS scan_status,"
                    " COALESCE(v.scan_findings, '[]'::jsonb) AS scan_findings"
                    " FROM skills s"
                    " LEFT JOIN skill_versions v ON v.id = s.active_version_id"
                    " ORDER BY s.name"
                )
            )
        ).all()
    return SkillPage(items=[_skill_out(row) for row in rows])


@skills_router.post("", status_code=201)
async def create_skill(body: SkillCreate, ctx: WorkspaceDep, deps: DepsDep) -> SkillOut:
    parsed, scan = _parse_and_scan(body.content_md)
    if body.origin not in CLIENT_SOURCE_KINDS:
        allowed = ", ".join(CLIENT_SOURCE_KINDS)
        raise ApiError(
            422,
            "validation_error",
            f"origin must be one of {allowed} — 'git' and 'template' are set by the server",
        )
    origin: SourceKind = body.origin
    skill_id = str(uuid7())
    version_id = str(uuid7())
    findings_json = json.dumps([finding.model_dump() for finding in scan.findings])
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text("INSERT INTO skills (id, workspace_id, name) VALUES (:id, :workspace_id, :name)"),
            {"id": skill_id, "workspace_id": ctx.workspace_id, "name": parsed.name},
        )
        await conn.execute(
            text(
                "INSERT INTO skill_versions"
                " (id, workspace_id, skill_id, version, content_md, description,"
                " scan_status, scan_findings)"
                " VALUES (:id, :workspace_id, :skill_id, 1, :content_md, :description,"
                " :scan_status, CAST(:scan_findings AS jsonb))"
            ),
            {
                "id": version_id,
                "workspace_id": ctx.workspace_id,
                "skill_id": skill_id,
                "content_md": body.content_md,
                "description": parsed.description,
                "scan_status": scan.status,
                "scan_findings": findings_json,
            },
        )
        await conn.execute(
            text(
                "UPDATE skills SET active_version_id = :version_id, updated_at = now()"
                " WHERE id = :id"
            ),
            {"version_id": version_id, "id": skill_id},
        )
        await upsert_source_ref(conn, ctx.workspace_id, skill_id, kind=origin)
        row = (
            await conn.execute(
                text(
                    "SELECT s.id, s.name, s.created_at, s.updated_at,"
                    " v.id::text AS skill_version_id, v.content_md, v.description,"
                    " v.version, v.scan_status::text AS scan_status, v.scan_findings"
                    " FROM skills s"
                    " JOIN skill_versions v ON v.id = s.active_version_id"
                    " WHERE s.id = :id"
                ),
                {"id": skill_id},
            )
        ).first()
    if row is None:
        raise ApiError(500, "internal", "skill create failed")
    await _dispatch_skill_scan(deps, ctx.workspace_id, version_id)
    return _skill_out(row)


class SkillImportBody(BaseModel):
    source: str  # a `tamtree.skill_sources` kind, e.g. "git"
    config: dict[str, Any] = {}


class SkillImportOut(BaseModel):
    created: list[str]
    updated: list[str]
    items: list[SkillOut]


@skills_router.post("/import-source", status_code=201)
async def import_skills_from_source(
    body: SkillImportBody, ctx: WorkspaceDep, deps: DepsDep
) -> SkillImportOut:
    """P9.6: import skills through a §17.8 `SkillSource` (v1 ships `git`).

    The source only fetches; every document takes the exact create/edit path —
    frontmatter parse, inline scan verdict, async `SkillScanWorkflow` dispatch —
    so fetched skills land in WS3 quarantine until scanned (D6: the source
    cannot bypass it). Upserts by frontmatter name: a re-import of the same
    repo lands as new versions, never duplicates."""
    sources = deps.registry.skill_sources()
    source = sources.get(body.source)
    if source is None:
        known = ", ".join(sorted(sources)) or "none installed"
        raise ApiError(
            422, "unknown_skill_source", f"no skill source {body.source!r} (available: {known})"
        )
    try:
        documents = await source.fetch(dict(body.config))
    except Exception as error:
        # A plugin boundary: sources are third-party code and may raise
        # anything; every failure surfaces as a plain-language 422.
        raise ApiError(422, "skill_source_error", str(error)) from error
    if not documents:
        raise ApiError(422, "no_skills_found", "the source returned no skills")

    # Parse + scan everything before the first write: one bad SKILL.md aborts
    # the whole import (same fail-closed posture as git sync).
    staged: list[tuple[Any, ScanResult, str, Any]] = []
    seen: set[str] = set()
    for document in documents:
        parsed, scan = _parse_and_scan(document.content_md)
        if parsed.name in seen:
            raise ApiError(
                422, "validation_error", f"the source has two skills named {parsed.name!r}"
            )
        seen.add(parsed.name)
        staged.append((parsed, scan, document.content_md, document))

    # D-SK4 provenance is recorded for the `git` source only: `skill_source_kind`
    # has no member for a third-party source, and inventing one ("plugin") would
    # put a trust cue in the UI that nothing downstream knows how to check. A
    # plugin-source skill therefore has no ref row and reads as inline — the
    # same honest default as a skill imported before this table existed.
    is_git = body.source == "git"
    repo_url = redact_repo_url(str(body.config.get("url") or "")) if is_git else None
    repo_ref = str(body.config.get("ref") or "") if is_git else None
    config_path = str(body.config.get("path") or "")

    created: list[str] = []
    updated: list[str] = []
    version_ids: list[str] = []
    rows: list[SkillRow] = []
    async with _tx(deps, ctx.workspace_id) as conn:
        for parsed, scan, content_md, document in staged:
            existing = (
                await conn.execute(
                    text("SELECT id FROM skills WHERE name = :name"), {"name": parsed.name}
                )
            ).first()
            if existing is None:
                skill_id = str(uuid7())
                version = 1
                await conn.execute(
                    text(
                        "INSERT INTO skills (id, workspace_id, name)"
                        " VALUES (:id, :workspace_id, :name)"
                    ),
                    {"id": skill_id, "workspace_id": ctx.workspace_id, "name": parsed.name},
                )
                created.append(parsed.name)
            else:
                skill_id = str(existing.id)
                version = int(
                    (
                        await conn.execute(
                            text(
                                "SELECT COALESCE(MAX(version), 0) + 1 AS v"
                                " FROM skill_versions WHERE skill_id = :id"
                            ),
                            {"id": skill_id},
                        )
                    ).scalar_one()
                )
                updated.append(parsed.name)
            version_id = str(uuid7())
            await conn.execute(
                text(
                    "INSERT INTO skill_versions"
                    " (id, workspace_id, skill_id, version, content_md, description,"
                    " scan_status, scan_findings)"
                    " VALUES (:id, :workspace_id, :skill_id, :version, :content_md,"
                    " :description, :scan_status, CAST(:scan_findings AS jsonb))"
                ),
                {
                    "id": version_id,
                    "workspace_id": ctx.workspace_id,
                    "skill_id": skill_id,
                    "version": version,
                    "content_md": content_md,
                    "description": parsed.description,
                    "scan_status": scan.status,
                    "scan_findings": json.dumps(
                        [finding.model_dump() for finding in scan.findings]
                    ),
                },
            )
            await conn.execute(
                text(
                    "UPDATE skills SET active_version_id = :version_id, updated_at = now()"
                    " WHERE id = :id"
                ),
                {"version_id": version_id, "id": skill_id},
            )
            if is_git:
                await upsert_source_ref(
                    conn,
                    ctx.workspace_id,
                    skill_id,
                    kind="git",
                    repo_url=repo_url,
                    repo_ref=repo_ref,
                    repo_path=repo_directory(
                        config_path, relative_from_source_ref(document.source_ref)
                    ),
                    imported_commit_sha=document.source_commit,
                    imported_frontmatter_version=frontmatter_version(content_md),
                    # Just fetched: this copy *is* the upstream one, and the
                    # check is throttled off `last_checked_at` (T6).
                    upstream_state="current" if document.source_commit else "unknown",
                    touch_checked_at=True,
                )
            version_ids.append(version_id)
            row = (
                await conn.execute(
                    text(
                        "SELECT s.id, s.name, s.created_at, s.updated_at,"
                        " v.id::text AS skill_version_id, v.content_md, v.description,"
                        " v.version, v.scan_status::text AS scan_status, v.scan_findings"
                        " FROM skills s"
                        " JOIN skill_versions v ON v.id = s.active_version_id"
                        " WHERE s.id = :id"
                    ),
                    {"id": skill_id},
                )
            ).first()
            if row is None:
                raise ApiError(500, "internal", "skill import failed")
            rows.append(row)
    for version_id in version_ids:
        await _dispatch_skill_scan(deps, ctx.workspace_id, version_id)
    return SkillImportOut(created=created, updated=updated, items=[_skill_out(r) for r in rows])


@skills_router.patch("/{skill_id}")
async def update_skill(
    skill_id: str, body: SkillUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> SkillOut:
    parsed, scan = _parse_and_scan(body.content_md)
    findings_json = json.dumps([finding.model_dump() for finding in scan.findings])
    async with _tx(deps, ctx.workspace_id) as conn:
        current = (
            await conn.execute(text("SELECT id FROM skills WHERE id = :id"), {"id": skill_id})
        ).first()
        if current is None:
            raise ApiError(404, "not_found", f"skill {skill_id} not found")
        next_version = (
            await conn.execute(
                text(
                    "SELECT COALESCE(MAX(version), 0) + 1 AS v"
                    " FROM skill_versions WHERE skill_id = :id"
                ),
                {"id": skill_id},
            )
        ).scalar_one()
        version_id = str(uuid7())
        await conn.execute(
            text("UPDATE skills SET name = :name, updated_at = now() WHERE id = :id"),
            {"name": parsed.name, "id": skill_id},
        )
        await conn.execute(
            text(
                "INSERT INTO skill_versions"
                " (id, workspace_id, skill_id, version, content_md, description,"
                " scan_status, scan_findings)"
                " VALUES (:id, :workspace_id, :skill_id, :version, :content_md,"
                " :description, :scan_status, CAST(:scan_findings AS jsonb))"
            ),
            {
                "id": version_id,
                "workspace_id": ctx.workspace_id,
                "skill_id": skill_id,
                "version": next_version,
                "content_md": body.content_md,
                "description": parsed.description,
                "scan_status": scan.status,
                "scan_findings": findings_json,
            },
        )
        await conn.execute(
            text(
                "UPDATE skills SET active_version_id = :version_id, updated_at = now()"
                " WHERE id = :id"
            ),
            {"version_id": version_id, "id": skill_id},
        )
        row = (
            await conn.execute(
                text(
                    "SELECT s.id, s.name, s.created_at, s.updated_at,"
                    " v.id::text AS skill_version_id, v.content_md, v.description,"
                    " v.version, v.scan_status::text AS scan_status, v.scan_findings"
                    " FROM skills s"
                    " JOIN skill_versions v ON v.id = s.active_version_id"
                    " WHERE s.id = :id"
                ),
                {"id": skill_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"skill {skill_id} not found")
    await _dispatch_skill_scan(deps, ctx.workspace_id, version_id)
    return _skill_out(row)


@skills_router.delete("/{skill_id}", status_code=204, response_class=Response)
async def delete_skill(skill_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM skills WHERE id = :id RETURNING id"), {"id": skill_id}
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"skill {skill_id} not found")
    return Response(status_code=204)
