"""Apps surface — `/api/apps` (D16 batch 6, D-RT8/D-RT9).

The control plane for the deployable unit: create an App, publish a version,
list what a workflow may pin. Three publish routes — `tamtree publish`, a
git-sync webhook, and `tamtree/publish-action` in the customer's own CI — all
arrive here, at one `POST /api/apps/{app_id}/versions`, so an entitlement rule
or an audit stamp is written once.

**Publishing is an editor act; creating an App is an admin one.** A version is
a change to code the workspace already decided to run, and the person iterating
on it is the developer — gating that at admin would push every publish through
someone who is not reading the diff. Creating an App is the decision to run a
new deployable unit at all, which is the governance moment, and it is where the
git binding (a repository this workspace will execute from) is set.

**An App is only useful on an entitled workspace, and the surface says so
rather than failing later.** Creating one is refused with 402 when the plan
does not include the App Runtime — the same distinction the runtime surface
draws: the feature exists and is being withheld, which is not a permission
error. Reading is never gated that way; a workspace whose plan lapsed can still
see what it has.

**Nothing here builds anything.** A published version lands `pending`, and
Pipeline B — a BuildKit job in the cluster — is what makes it `ready`. So the
`201` from a publish means "recorded and queued", never "running", and the
response says which state it is in rather than implying the other.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tamtree_server.app_runtime import APP_RUNTIME_FEATURE
from tamtree_server.apps import (
    LANGUAGES,
    AppManifest,
    content_hash,
    parse_manifest,
    publish_version,
)
from tamtree_server.audit import record_audit
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["apps_router"]

apps_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

#: The publish payload's ceiling. An App is source, not assets: a tree this
#: large is a build context that wants a git binding rather than a POST body,
#: and accepting it here would mean holding it in the API process's memory to
#: hash it. The git-sync route has no such limit because it never passes
#: through here.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

#: Per file, so one pathological blob cannot consume the whole budget while
#: looking like a reasonable tree.
MAX_FILE_BYTES = 2 * 1024 * 1024

MAX_FILES = 200


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": workspace_id},
        )
        yield conn


def _principal_user_id(principal: str) -> str | None:
    """The acting user's id when the principal is a user, else None — the same
    helper the other surfaces carry, for the same nullable column."""
    return principal[len("user:") :] if principal.startswith("user:") else None


class AppIn(BaseModel):
    slug: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    language: str = "python"
    source_kind: str = "editor"
    git_repo_url: str | None = None
    git_ref: str | None = None
    git_path: str | None = None


class AppOut(BaseModel):
    id: str
    slug: str
    name: str
    description: str | None = None
    language: str
    source_kind: str
    git_repo_url: str | None = None
    git_ref: str | None = None
    git_path: str | None = None
    #: `max(version)`, computed rather than stored. There is deliberately no
    #: `current_version` column: a floating pointer would be dispatched against,
    #: and then a merge to main would change a running workflow. This is for a
    #: person reading a list, not for the engine.
    latest_version: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class VersionOut(BaseModel):
    id: str
    version: int
    label: str | None = None
    content_hash: str
    entrypoints: list[str]
    status: str
    status_reason: str | None = None
    image_digest: str | None = None
    #: True when this publish inserted a version; False when identical bytes
    #: were already published and this is the version that already carried them.
    created: bool = True
    created_at: datetime | None = None
    built_at: datetime | None = None


class PublishIn(BaseModel):
    """One tree, one manifest.

    `files` maps a repo-relative path to **base64** content. Base64 rather than
    text because an App may legitimately contain a binary fixture, and a JSON
    string cannot carry arbitrary bytes — encoding at the edge beats discovering
    at build time that a file was mangled in transit.
    """

    manifest: dict[str, Any]
    files: dict[str, str]
    label: str | None = None
    source_ref: str | None = None


async def _require_entitlement(deps: V1Deps, workspace_id: str) -> None:
    gate = deps.registry.entitlement_gate()
    if not await gate.check(workspace_id, APP_RUNTIME_FEATURE):
        # 402, not 403: the plan withholds it, the caller's role does not.
        raise ApiError(
            402, "entitlement_denied", "this workspace's plan does not include the App Runtime"
        )


def _decode(files: dict[str, str]) -> dict[str, bytes]:
    """Base64 in, bytes out, with every limit checked before anything is kept.

    Paths are validated here rather than at build time because a build context
    is written to a filesystem: `../` in a path is a directory traversal against
    the builder, and an absolute path is the same bug spelled differently. Both
    are refused at the edge, where the caller can still be told which file.
    """
    if not files:
        raise ApiError(422, "invalid_files", "a version must contain at least one file")
    if len(files) > MAX_FILES:
        raise ApiError(422, "invalid_files", f"an app can contain at most {MAX_FILES} files")

    decoded: dict[str, bytes] = {}
    total = 0
    for path, encoded in files.items():
        if not path or path.startswith("/") or ".." in path.split("/") or "\\" in path:
            raise ApiError(
                422,
                "invalid_files",
                f"{path!r} is not a valid relative path inside the app",
            )
        try:
            payload = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ApiError(422, "invalid_files", f"{path}: content is not valid base64") from error
        if len(payload) > MAX_FILE_BYTES:
            raise ApiError(
                422, "invalid_files", f"{path}: file is larger than {MAX_FILE_BYTES} bytes"
            )
        total += len(payload)
        if total > MAX_UPLOAD_BYTES:
            raise ApiError(
                422,
                "invalid_files",
                f"the app is larger than {MAX_UPLOAD_BYTES} bytes — "
                "publish it from a git binding instead",
            )
        decoded[path] = payload
    return decoded


def _manifest_or_422(raw: Any, *, language: str) -> AppManifest:
    try:
        return parse_manifest(raw, language=language)
    except ValueError as error:
        # `parse_manifest` and `build_packages` both raise plain-language
        # messages aimed at a developer at a terminal. Passing one through beats
        # replacing it with a generic "invalid manifest".
        raise ApiError(422, "invalid_manifest", str(error)) from error


@apps_router.get("/apps")
async def list_apps(ctx: WorkspaceDep, deps: DepsDep) -> list[AppOut]:
    """Every App in this workspace, newest first, with its latest version.

    Not entitlement-gated: a workspace whose plan lapsed can still see what it
    has. Hiding a customer's own inventory because of a billing state is how
    data appears to have been deleted.
    """
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT a.*, ("
                    "  SELECT MAX(version) FROM app_versions v WHERE v.app_id = a.id"
                    ") AS latest_version"
                    " FROM apps a WHERE a.workspace_id = :ws"
                    " ORDER BY a.created_at DESC"
                ),
                {"ws": ctx.workspace_id},
            )
        ).mappings()
        return [AppOut(**{**row, "id": str(row["id"])}) for row in rows]


@apps_router.post("/apps", status_code=201)
async def create_app(body: AppIn, ctx: WorkspaceDep, deps: DepsDep) -> AppOut:
    """Register a deployable unit.

    The language is fixed here and never changes: every published version, its
    resolved package set and its built image are derived from it, and none of
    them can be reinterpreted. An App that needs the other language is a
    different App.
    """
    await _require_entitlement(deps, ctx.workspace_id)

    if body.language not in LANGUAGES:
        raise ApiError(422, "invalid_language", f"language must be one of {', '.join(LANGUAGES)}")
    if body.source_kind == "git" and not (body.git_repo_url and body.git_ref):
        raise ApiError(
            422, "invalid_source", "a git-sourced app needs both git_repo_url and git_ref"
        )
    if body.source_kind != "git" and body.git_repo_url:
        raise ApiError(
            422, "invalid_source", "git_repo_url is only meaningful when source_kind is 'git'"
        )

    async with _tx(deps, ctx.workspace_id) as conn:
        clash = (
            await conn.execute(
                text("SELECT 1 FROM apps WHERE workspace_id = :ws AND slug = :slug"),
                {"ws": ctx.workspace_id, "slug": body.slug},
            )
        ).first()
        if clash is not None:
            raise ApiError(409, "conflict", f"an app named {body.slug!r} already exists")

        row = (
            (
                await conn.execute(
                    text(
                        "INSERT INTO apps"
                        " (workspace_id, slug, name, description, language, source_kind,"
                        "  git_repo_url, git_ref, git_path, created_by)"
                        " VALUES (:ws, :slug, :name, :description, :language, :source_kind,"
                        "         :repo, :ref, :path, CAST(:by AS uuid))"
                        " RETURNING *"
                    ),
                    {
                        "ws": ctx.workspace_id,
                        "slug": body.slug,
                        "name": body.name,
                        "description": body.description,
                        "language": body.language,
                        "source_kind": body.source_kind,
                        "repo": body.git_repo_url,
                        "ref": body.git_ref,
                        "path": body.git_path,
                        "by": _principal_user_id(ctx.principal),
                    },
                )
            )
            .mappings()
            .first()
        )
        assert row is not None
        await record_audit(
            conn,
            ctx,
            action="app.created",
            target_type="app",
            target_id=str(row["id"]),
            metadata={"slug": body.slug, "language": body.language, "source": body.source_kind},
        )
        return AppOut(**{**row, "id": str(row["id"]), "latest_version": None})


@apps_router.get("/apps/{app_id}/versions")
async def list_versions(app_id: str, ctx: WorkspaceDep, deps: DepsDep) -> list[VersionOut]:
    """This App's published versions, newest first — what an App node may pin."""
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT * FROM app_versions WHERE app_id = CAST(:app AS uuid)"
                    " AND workspace_id = :ws ORDER BY version DESC"
                ),
                {"app": app_id, "ws": ctx.workspace_id},
            )
        ).mappings()
        return [
            VersionOut(**{**row, "id": str(row["id"]), "entrypoints": list(row["entrypoints"])})
            for row in rows
        ]


@apps_router.post("/apps/{app_id}/versions", status_code=201)
async def publish(app_id: str, body: PublishIn, ctx: WorkspaceDep, deps: DepsDep) -> VersionOut:
    """Publish an immutable version. The one door all three publish routes use.

    Republishing an unchanged tree returns the version that already carries
    those bytes, with `created=false` and a `200`-shaped body under the `201` —
    which is what makes "merge to main = new App version" safe to wire to every
    push. A CI run that changed nothing costs a lookup, not a build, and the
    workflows pinned to that version keep meaning what they meant.
    """
    await _require_entitlement(deps, ctx.workspace_id)

    files = _decode(body.files)
    digest = content_hash(files)

    async with _tx(deps, ctx.workspace_id) as conn:
        app = (
            await conn.execute(
                text(
                    "SELECT id, slug, language FROM apps"
                    " WHERE id = CAST(:app AS uuid) AND workspace_id = :ws"
                ),
                {"app": app_id, "ws": ctx.workspace_id},
            )
        ).first()
        if app is None:
            raise ApiError(404, "not_found", "no such app")

        manifest = _manifest_or_422(body.manifest, language=str(app.language))
        published = await publish_version(
            conn,
            workspace_id=ctx.workspace_id,
            app_id=str(app.id),
            manifest=manifest,
            files_hash=digest,
            published_by=_principal_user_id(ctx.principal),
            label=body.label,
            source_ref=body.source_ref,
        )

        if published.created:
            # Only a real publish is audited. Auditing a no-op republish would
            # fill the log with a webhook's heartbeat and bury the events that
            # changed something.
            await record_audit(
                conn,
                ctx,
                action="app.version_published",
                target_type="app",
                target_id=str(app.id),
                metadata={
                    "slug": str(app.slug),
                    "version": published.version,
                    "content_hash": digest,
                    "entrypoints": manifest.entrypoints,
                    "source_ref": body.source_ref,
                },
            )

        row = (
            (
                await conn.execute(
                    text("SELECT * FROM app_versions WHERE id = :id"),
                    {"id": published.id},
                )
            )
            .mappings()
            .first()
        )
        assert row is not None
        return VersionOut(
            **{
                **row,
                "id": str(row["id"]),
                "entrypoints": list(row["entrypoints"]),
                "created": published.created,
            }
        )
