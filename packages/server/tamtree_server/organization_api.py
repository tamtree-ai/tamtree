"""P9.3 flow organization (WS5/WS7): `/api/projects`, `/api/folders`,
`/api/tags` — the CRUD surface for the tables that have existed since
migration 0002 with zero API.

OSS semantics (§8): purely organizational — no project-level ACLs (ee/).
Folders nest (`parent_id`, cycle-guarded) and optionally belong to a
project; tags are unique per workspace by name. Flow assignment lives on
the studio flows surface (`PUT /api/flows/{id}/organization`). Deletion
side effects follow the 0002 FKs: deleting a folder cascades child folders
and nulls `flows.folder_id`; deleting a project nulls `folders.project_id`;
deleting a tag detaches it from every flow.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_kernel.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["organization_router"]

organization_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

_MAX_FOLDER_DEPTH = 100  # cycle guard bound; also the practical nesting cap


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


# -- schemas ------------------------------------------------------------------


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    items: list[ProjectOut]


class FolderIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    parent_id: str | None = None
    project_id: str | None = None


class FolderOut(BaseModel):
    id: str
    name: str
    parent_id: str | None
    project_id: str | None
    created_at: datetime
    updated_at: datetime


class FolderList(BaseModel):
    items: list[FolderOut]


class TagIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class TagOut(BaseModel):
    id: str
    name: str
    created_at: datetime


class TagList(BaseModel):
    items: list[TagOut]


# -- projects -------------------------------------------------------------------


def _project_out(row: Any) -> ProjectOut:
    return ProjectOut(
        id=str(row.id),
        name=row.name,
        description=row.description,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@organization_router.get("/projects")
async def list_projects(deps: DepsDep, ctx: WorkspaceDep) -> ProjectList:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT id, name, description, created_at, updated_at"
                    " FROM projects ORDER BY name"
                )
            )
        ).all()
    return ProjectList(items=[_project_out(row) for row in rows])


@organization_router.post("/projects", status_code=201)
async def create_project(body: ProjectIn, deps: DepsDep, ctx: WorkspaceDep) -> ProjectOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "INSERT INTO projects (id, workspace_id, name, description)"
                    " VALUES (:id, :ws, :name, :description)"
                    " RETURNING id, name, description, created_at, updated_at"
                ),
                {
                    "id": str(uuid7()),
                    "ws": ctx.workspace_id,
                    "name": body.name,
                    "description": body.description,
                },
            )
        ).one()
    return _project_out(row)


@organization_router.patch("/projects/{project_id}")
async def update_project(
    project_id: str, body: ProjectIn, deps: DepsDep, ctx: WorkspaceDep
) -> ProjectOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "UPDATE projects SET name = :name, description = :description,"
                    " updated_at = now() WHERE id = :id"
                    " RETURNING id, name, description, created_at, updated_at"
                ),
                {"id": project_id, "name": body.name, "description": body.description},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"project {project_id} not found")
    return _project_out(row)


@organization_router.delete("/projects/{project_id}", status_code=204)
async def delete_project(project_id: str, deps: DepsDep, ctx: WorkspaceDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        deleted = (
            await conn.execute(
                text("DELETE FROM projects WHERE id = :id RETURNING id"), {"id": project_id}
            )
        ).first()
    if deleted is None:
        raise ApiError(404, "not_found", f"project {project_id} not found")
    return Response(status_code=204)


# -- folders --------------------------------------------------------------------


def _folder_out(row: Any) -> FolderOut:
    return FolderOut(
        id=str(row.id),
        name=row.name,
        parent_id=str(row.parent_id) if row.parent_id is not None else None,
        project_id=str(row.project_id) if row.project_id is not None else None,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _check_folder_refs(conn: AsyncConnection, folder_id: str | None, body: FolderIn) -> None:
    """422 on a dangling parent/project reference (RLS makes a foreign
    workspace's id look nonexistent); 409 on a parent cycle."""
    if body.project_id is not None:
        exists = (
            await conn.execute(
                text("SELECT 1 FROM projects WHERE id = :id"), {"id": body.project_id}
            )
        ).first()
        if exists is None:
            raise ApiError(422, "validation_error", f"project {body.project_id} not found")
    if body.parent_id is None:
        return
    if body.parent_id == folder_id:
        raise ApiError(409, "conflict", "A folder cannot be its own parent")
    ancestor: str | None = body.parent_id
    for _ in range(_MAX_FOLDER_DEPTH):
        row = (
            await conn.execute(
                text("SELECT parent_id FROM folders WHERE id = :id"), {"id": ancestor}
            )
        ).first()
        if row is None:
            if ancestor == body.parent_id:
                raise ApiError(422, "validation_error", f"folder {body.parent_id} not found")
            return  # walked off the top of the tree — no cycle
        if folder_id is not None and str(row.parent_id) == folder_id:
            raise ApiError(409, "conflict", "Moving this folder would create a cycle")
        ancestor = str(row.parent_id) if row.parent_id is not None else None
        if ancestor is None:
            return
    raise ApiError(409, "conflict", f"Folder nesting exceeds {_MAX_FOLDER_DEPTH} levels")


@organization_router.get("/folders")
async def list_folders(deps: DepsDep, ctx: WorkspaceDep) -> FolderList:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT id, name, parent_id, project_id, created_at, updated_at"
                    " FROM folders ORDER BY name"
                )
            )
        ).all()
    return FolderList(items=[_folder_out(row) for row in rows])


@organization_router.post("/folders", status_code=201)
async def create_folder(body: FolderIn, deps: DepsDep, ctx: WorkspaceDep) -> FolderOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _check_folder_refs(conn, None, body)
        row = (
            await conn.execute(
                text(
                    "INSERT INTO folders (id, workspace_id, name, parent_id, project_id)"
                    " VALUES (:id, :ws, :name, :parent_id, :project_id)"
                    " RETURNING id, name, parent_id, project_id, created_at, updated_at"
                ),
                {
                    "id": str(uuid7()),
                    "ws": ctx.workspace_id,
                    "name": body.name,
                    "parent_id": body.parent_id,
                    "project_id": body.project_id,
                },
            )
        ).one()
    return _folder_out(row)


@organization_router.patch("/folders/{folder_id}")
async def update_folder(
    folder_id: str, body: FolderIn, deps: DepsDep, ctx: WorkspaceDep
) -> FolderOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _check_folder_refs(conn, folder_id, body)
        row = (
            await conn.execute(
                text(
                    "UPDATE folders SET name = :name, parent_id = :parent_id,"
                    " project_id = :project_id, updated_at = now() WHERE id = :id"
                    " RETURNING id, name, parent_id, project_id, created_at, updated_at"
                ),
                {
                    "id": folder_id,
                    "name": body.name,
                    "parent_id": body.parent_id,
                    "project_id": body.project_id,
                },
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"folder {folder_id} not found")
    return _folder_out(row)


@organization_router.delete("/folders/{folder_id}", status_code=204)
async def delete_folder(folder_id: str, deps: DepsDep, ctx: WorkspaceDep) -> Response:
    """Child folders cascade; flows in the tree fall back to unfiled
    (`flows.folder_id` is ON DELETE SET NULL)."""
    async with _tx(deps, ctx.workspace_id) as conn:
        deleted = (
            await conn.execute(
                text("DELETE FROM folders WHERE id = :id RETURNING id"), {"id": folder_id}
            )
        ).first()
    if deleted is None:
        raise ApiError(404, "not_found", f"folder {folder_id} not found")
    return Response(status_code=204)


# -- tags -----------------------------------------------------------------------


@organization_router.get("/tags")
async def list_tags(deps: DepsDep, ctx: WorkspaceDep) -> TagList:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(text("SELECT id, name, created_at FROM tags ORDER BY name"))
        ).all()
    return TagList(items=[TagOut(id=str(r.id), name=r.name, created_at=r.created_at) for r in rows])


@organization_router.post("/tags", status_code=201)
async def create_tag(body: TagIn, deps: DepsDep, ctx: WorkspaceDep) -> TagOut:
    try:
        async with _tx(deps, ctx.workspace_id) as conn:
            row = (
                await conn.execute(
                    text(
                        "INSERT INTO tags (id, workspace_id, name) VALUES (:id, :ws, :name)"
                        " RETURNING id, name, created_at"
                    ),
                    {"id": str(uuid7()), "ws": ctx.workspace_id, "name": body.name},
                )
            ).one()
    except IntegrityError as error:  # UNIQUE (workspace_id, name)
        raise ApiError(409, "conflict", f"A tag named '{body.name}' already exists") from error
    return TagOut(id=str(row.id), name=row.name, created_at=row.created_at)


@organization_router.delete("/tags/{tag_id}", status_code=204)
async def delete_tag(tag_id: str, deps: DepsDep, ctx: WorkspaceDep) -> Response:
    """Detaches the tag from every flow (`flow_tags` cascade)."""
    async with _tx(deps, ctx.workspace_id) as conn:
        deleted = (
            await conn.execute(text("DELETE FROM tags WHERE id = :id RETURNING id"), {"id": tag_id})
        ).first()
    if deleted is None:
        raise ApiError(404, "not_found", f"tag {tag_id} not found")
    return Response(status_code=204)
