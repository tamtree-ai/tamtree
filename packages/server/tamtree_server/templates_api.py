"""P9.4 template packages (D12, §17.9) — the studio import/export surface.

- `GET /api/flows/{flow_id}/export` streams the flow's dependency closure as
  a template zip (secret-scanned before a byte leaves the workspace).
- `POST /api/templates/inspect` runs the fail-fast half of the import pipeline
  (manifest + plugin validation, secret scan, security summary, requirement
  slots) without writing anything — the wizard's mapping step reads this.
- `POST /api/templates/import` re-verifies and installs everything as drafts
  in one transaction, with the importer's credential/model bindings; async
  skill scans dispatch post-commit (P7.8).
- `GET /api/templates/gallery` lists the packaged examples shipped with the
  instance (`examples/templates/`); import accepts `gallery: <name>`.

Packages travel as base64 in JSON bodies (they are small — 5 MB cap) or by
URL (fetched through the SSRF-safe client). Route minimums live in the P9.3
authz matrix (editor; gallery viewer).
"""

import base64
import binascii
import io
import zipfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk import SafeHttpClient, TemplateManifest, WorkspaceContext

from tamtree_server.audit import _actor_user_id, record_audit
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.seed import default_examples_dir
from tamtree_server.skills_api import _dispatch_skill_scan
from tamtree_server.template_io import (
    MANIFEST_PATH,
    MAX_PACKAGE_BYTES,
    InstallResult,
    PackageGrants,
    TemplateError,
    TemplatePackage,
    check_plugin_requirements,
    derive_package_grants,
    export_flow_package,
    install_template_package,
    lint_external_slot_refs,
    package_to_zip,
    parse_package_zip,
    scan_package_for_secrets,
)
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["gallery_dir", "templates_router"]

templates_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


def _api_error(error: TemplateError) -> ApiError:
    status = {"not_found": 404, "resource_exists": 409}.get(error.code, 422)
    return ApiError(status, error.code, error.message, detail=error.detail)


# -- schemas ------------------------------------------------------------------


class PackageSource(BaseModel):
    """Exactly one of: inline package bytes, a URL, or a gallery entry."""

    data_base64: str | None = None
    url: str | None = None
    gallery: str | None = None


class InspectRequest(PackageSource):
    pass


class ImportRequest(PackageSource):
    credentials: dict[str, str] = Field(default_factory=dict)  # slot -> credential id
    models: dict[str, str] = Field(default_factory=dict)  # slot -> model profile id
    # H9/D-H7: required when the derived grants summary is non-empty. Additive and
    # defaulted false, so a package that reaches nothing installs exactly as
    # before — but one that will call a vendor with your credential does not
    # install without someone saying so.
    acknowledged_grants: bool = False


class ResourceSummary(BaseModel):
    kind: str
    name: str
    display_name: str


class SecuritySummary(BaseModel):
    """What the importer confirms before installing (§17.9 security pass)."""

    skills_scanned_async: list[str]  # names — quarantine machinery re-scans them
    code_nodes: list[str]  # "flow-slug/node-id" — flagged for explicit review
    tools_expected: list[str]  # environment-bound; the importer reconnects
    policies_installed_as_advisory: list[str]


class CredentialSlotOut(BaseModel):
    slot: str
    type: str


class ModelSlotOut(BaseModel):
    slot: str
    capability: str


class PluginRequirementOut(BaseModel):
    name: str
    contracts: dict[str, str]


class GrantEndpointOut(BaseModel):
    host: str
    resources: list[str]
    user_supplied: bool = Field(
        default=False,
        description=(
            "True when the host is a `{param.…}` template the installer fills in later, "
            "rather than a fixed address. Shown rather than hidden: 'this package sends "
            "your data somewhere you will type in' is a trust fact, not an unknown."
        ),
    )


class GrantCredentialOut(BaseModel):
    type: str
    resources: list[str]


class GrantAdditionOut(BaseModel):
    kind: str
    name: str
    version: int


class GrantsOut(BaseModel):
    """What installing this package lets it do (H9/D-H7).

    Derived server-side from the package's *validated* specs — the same objects
    the runtime executes — never from anything the publisher wrote in prose. A
    package cannot understate its own reach because it is not asked to state it.
    """

    endpoints: list[GrantEndpointOut] = Field(default_factory=list)
    credentials: list[GrantCredentialOut] = Field(default_factory=list)
    adds: list[GrantAdditionOut] = Field(default_factory=list)
    settings: list[str] = Field(default_factory=list)


class InspectResponse(BaseModel):
    name: str
    version: str
    description: str
    resources: list[ResourceSummary]
    credentials: list[CredentialSlotOut]
    models: list[ModelSlotOut]
    plugins: list[PluginRequirementOut]
    security: SecuritySummary
    grants: GrantsOut = Field(
        default_factory=GrantsOut,
        description=(
            "H9: what the package will be able to do once installed. Empty for a "
            "pure-content package, which then needs no confirmation step."
        ),
    )


class ImportResponse(BaseModel):
    install_id: str
    flows: dict[str, str]
    agents: dict[str, str]
    skills: dict[str, str]
    personas: dict[str, str]
    knowledge_bases: dict[str, str]
    policies: dict[str, str]


class GalleryEntry(BaseModel):
    name: str
    version: str
    description: str


class GalleryPage(BaseModel):
    items: list[GalleryEntry]


# -- package acquisition ------------------------------------------------------


def gallery_dir() -> Path:
    return default_examples_dir() / "templates"


def _load_gallery_package(name: str) -> bytes:
    """Zip up one packaged example directory on the fly."""
    root = gallery_dir()
    directory = (root / name).resolve()
    if (
        not str(directory).startswith(str(root.resolve()))
        or not (directory / MANIFEST_PATH).is_file()
    ):
        raise ApiError(404, "not_found", f"gallery template {name!r} not found")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(directory).as_posix())
    return buffer.getvalue()


async def _fetch_url(url: str) -> bytes:
    """Fetch a package over HTTPS through the SSRF-safe client (§17.6 rules:
    scheme allowlist, private/link-local address refusal)."""
    if not url.startswith("https://"):
        raise ApiError(422, "validation_error", "template URLs must be https")
    try:
        async with SafeHttpClient(max_response_bytes=MAX_PACKAGE_BYTES) as client:
            response = await client.get(url)
    except Exception as error:  # the client raises on unsafe/failed fetches
        raise ApiError(422, "fetch_failed", f"could not fetch the template: {error}") from error
    if response.status_code != 200:
        raise ApiError(422, "fetch_failed", f"template URL answered {response.status_code}")
    return bytes(response.content)


async def _acquire(source: PackageSource) -> TemplatePackage:
    provided = [
        value for value in (source.data_base64, source.url, source.gallery) if value is not None
    ]
    if len(provided) != 1:
        raise ApiError(
            422, "validation_error", "provide exactly one of data_base64, url, or gallery"
        )
    if source.data_base64 is not None:
        try:
            data = base64.b64decode(source.data_base64, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ApiError(422, "validation_error", "data_base64 is not valid base64") from error
    elif source.url is not None:
        data = await _fetch_url(source.url)
    else:
        data = _load_gallery_package(str(source.gallery))
    try:
        return parse_package_zip(data)
    except TemplateError as error:
        raise _api_error(error) from error


# A2: the `InstallResult` field name and the `template_install_resources.kind`
# it records as. `skill_versions` is deliberately absent — it is a second map
# over the same skills already covered by `skills`.
_RESOURCE_KIND_FIELDS: tuple[tuple[str, str], ...] = (
    ("flows", "Flow"),
    ("agents", "Agent"),
    ("skills", "Skill"),
    ("personas", "Persona"),
    ("knowledge_bases", "KnowledgeBase"),
    ("policies", "Policy"),
    ("knowledge_sources", "KnowledgeSource"),
    ("nodes", "Node"),
)


def _install_source(body: PackageSource) -> tuple[str, str | None]:
    """The same discriminator `_acquire` validated, restated as
    `template_installs.source_kind` / `source_ref` — gallery slug or URL,
    `None` for an inline upload."""
    if body.gallery is not None:
        return "gallery", body.gallery
    if body.url is not None:
        return "url", body.url
    return "file", None


async def _record_install(
    conn: AsyncConnection,
    ctx: WorkspaceContext,
    body: ImportRequest,
    package: TemplatePackage,
    result: InstallResult,
) -> tuple[str, int]:
    """A1/A2: one `template_installs` row for the import event, one
    `template_install_resources` row per created resource. Runs inside the
    caller's install transaction, so a mid-install failure leaves no orphan
    provenance rows (the `0035` guarantee)."""
    source_kind, source_ref = _install_source(body)
    install_id = (
        await conn.execute(
            text(
                "INSERT INTO template_installs"
                " (workspace_id, package_name, package_version, source_kind,"
                "  source_ref, acknowledged_grants, imported_by)"
                " VALUES (:ws, :name, :version, CAST(:source_kind AS template_source_kind),"
                "  :source_ref, :acknowledged, :imported_by)"
                " RETURNING id"
            ),
            {
                "ws": ctx.workspace_id,
                "name": package.manifest.metadata.name,
                "version": package.manifest.metadata.version,
                "source_kind": source_kind,
                "source_ref": source_ref,
                "acknowledged": bool(body.acknowledged_grants),
                "imported_by": _actor_user_id(ctx.principal),
            },
        )
    ).scalar_one()

    resource_count = 0
    for field_name, kind in _RESOURCE_KIND_FIELDS:
        created: dict[str, str] = getattr(result, field_name)
        for slug, resource_id in created.items():
            await conn.execute(
                text(
                    "INSERT INTO template_install_resources"
                    " (workspace_id, install_id, kind, slug, resource_id)"
                    " VALUES (:ws, :install_id, :kind, :slug, :resource_id)"
                ),
                {
                    "ws": ctx.workspace_id,
                    "install_id": install_id,
                    "kind": kind,
                    "slug": slug,
                    "resource_id": resource_id,
                },
            )
            resource_count += 1
    return str(install_id), resource_count


# -- routes ---------------------------------------------------------------------


@templates_router.get("/flows/{flow_id}/export")
async def export_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    """The flow + its dependency closure as a downloadable template zip."""
    async with _tx(deps, ctx.workspace_id) as conn:
        try:
            package = await export_flow_package(conn, deps.registry, flow_id)
        except TemplateError as error:
            raise _api_error(error) from error
        await record_audit(
            conn, ctx, action="template.export", target_type="flow", target_id=flow_id
        )
    data = package_to_zip(package)
    filename = f"{package.manifest.metadata.name}-template.zip"
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _inspect_response(package: TemplatePackage, deps: V1Deps) -> InspectResponse:
    check_plugin_requirements(package, deps.registry)
    scan_package_for_secrets(package)
    lint_external_slot_refs(package)

    # §17.9 security pass: anything executing author-supplied code gets
    # flagged for explicit review — detected by a manifest param of type
    # "code" so plugin-provided code nodes are covered too
    manifests = {name: impl.manifest for name, impl in deps.registry.nodes().items()}
    code_types = {
        name
        for name, manifest in manifests.items()
        if any(param.type == "code" for param in manifest.params)
    }
    code_nodes: list[str] = []
    for _, resource in package.resources:
        if resource.kind != "Flow":
            continue
        for node in resource.spec.get("nodes", []):
            if str(node.get("type", "")) in code_types:
                code_nodes.append(f"{resource.metadata.name}/{node.get('id', '?')}")

    requires = package.manifest.spec.requires
    meta = package.manifest.metadata
    return InspectResponse(
        name=meta.name,
        version=meta.version,
        description=meta.description,
        resources=[
            ResourceSummary(
                kind=resource.kind,
                name=resource.metadata.name,
                display_name=resource.metadata.display_name or resource.metadata.name,
            )
            for _, resource in package.resources
        ],
        credentials=[CredentialSlotOut(slot=c.slot, type=c.type) for c in requires.credentials],
        models=[ModelSlotOut(slot=m.slot, capability=m.capability) for m in requires.models],
        plugins=[
            PluginRequirementOut(name=p.name, contracts=dict(p.contracts)) for p in requires.plugins
        ],
        grants=_grants_out(derive_package_grants(package)),
        security=SecuritySummary(
            skills_scanned_async=[r.metadata.name for r in package.by_kind("Skill")],
            code_nodes=code_nodes,
            tools_expected=[t.name for t in requires.tools],
            policies_installed_as_advisory=[r.metadata.name for r in package.by_kind("Policy")],
        ),
    )


def _grants_out(grants: PackageGrants) -> GrantsOut:
    return GrantsOut(
        endpoints=[
            GrantEndpointOut(
                host=endpoint.host,
                resources=endpoint.resources,
                user_supplied=endpoint.user_supplied,
            )
            for endpoint in grants.endpoints
        ],
        credentials=[
            GrantCredentialOut(type=credential.type, resources=credential.resources)
            for credential in grants.credentials
        ],
        adds=[
            GrantAdditionOut(kind=addition.kind, name=addition.name, version=addition.version)
            for addition in grants.adds
        ],
        settings=list(grants.settings),
    )


@templates_router.post("/templates/inspect")
async def inspect_template(
    body: InspectRequest, ctx: WorkspaceDep, deps: DepsDep
) -> InspectResponse:
    package = await _acquire(body)
    try:
        return _inspect_response(package, deps)
    except TemplateError as error:
        raise _api_error(error) from error


@templates_router.post("/templates/import", status_code=201)
async def import_template(body: ImportRequest, ctx: WorkspaceDep, deps: DepsDep) -> ImportResponse:
    package = await _acquire(body)
    grants = derive_package_grants(package)
    if not grants.is_empty() and not body.acknowledged_grants:
        # The consent gate (H9). A 422 rather than a silent install: the summary
        # comes back with the refusal, so a client that has not shown it can,
        # and a headless caller (git sync, CI) sees exactly what it is agreeing
        # to when it sets the flag.
        raise ApiError(
            422,
            "grants_not_acknowledged",
            "this package can reach external endpoints or use credentials — "
            "review what it will be able to do, then import with "
            "`acknowledged_grants: true`",
            detail=_grants_out(grants).model_dump(mode="json"),
        )
    async with _tx(deps, ctx.workspace_id) as conn:
        try:
            result = await install_template_package(
                conn,
                ctx.workspace_id,
                deps.registry,
                package,
                credential_map=dict(body.credentials),
                model_map=dict(body.models),
            )
        except TemplateError as error:
            raise _api_error(error) from error
        install_id, resource_count = await _record_install(conn, ctx, body, package, result)
        await record_audit(
            conn,
            ctx,
            action="template.import",
            target_type="template",
            target_id=install_id,
            metadata={
                "template": package.manifest.metadata.name,
                "version": package.manifest.metadata.version,
                "flows": len(result.flows),
                "resource_count": resource_count,
                # SEC-H1's pattern: record *what* was consented to, not merely
                # that consent happened. An audit row saying "they agreed" is
                # unanswerable six months later; one carrying the summary is not.
                "grants": _grants_out(grants).model_dump(mode="json"),
                "acknowledged_grants": bool(body.acknowledged_grants),
            },
        )
    # imported skills go through the WS3 quarantine machinery: the async
    # injection re-scan dispatches after the install commits (P7.8)
    for version_id in result.skill_versions.values():
        await _dispatch_skill_scan(deps, ctx.workspace_id, version_id)
    return ImportResponse(
        install_id=install_id,
        flows=result.flows,
        agents=result.agents,
        skills=result.skills,
        personas=result.personas,
        knowledge_bases=result.knowledge_bases,
        policies=result.policies,
    )


@templates_router.get("/templates/gallery")
async def list_gallery(ctx: WorkspaceDep, deps: DepsDep) -> GalleryPage:
    """The packaged examples shipped with this instance (WS9 first-run
    gallery); each entry imports via `{"gallery": name}` (the directory name)."""
    items: list[GalleryEntry] = []
    root = gallery_dir()
    if root.is_dir():
        for manifest_path in sorted(root.glob(f"*/{MANIFEST_PATH}")):
            try:
                manifest = TemplateManifest.model_validate(
                    yaml.safe_load(manifest_path.read_text())
                )
            except (ValueError, yaml.YAMLError):
                continue  # a broken example never breaks the gallery
            items.append(
                GalleryEntry(
                    name=manifest_path.parent.name,
                    version=manifest.metadata.version,
                    description=manifest.metadata.description,
                )
            )
    return GalleryPage(items=items)
