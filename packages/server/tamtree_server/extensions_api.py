"""§17.8 `/api/extensions` — one inventory and one probe for every family (G9).

Closes M3's UI half and M6. Before this, the frontend learned what it could
offer by asking a *per-vendor* question: `/api/vector-stores` returned three
fields, an Ollama probe lived at its own route with a hardcoded model-name
heuristic, and every bring-your-own connector needed a hand-written React form
listing its fields. That is the shape that puts vendors in core — each new one is
a route, a form and a release.

Here instead: **the manifest is the API.** One listing merges both tiers and
returns each extension's `ExtensionManifest`, which already describes its params
and credentials in the same `ParamField` vocabulary the studio's param renderers
speak (D-G2). The UI branches on `tier` only to show provenance; it never
branches on vendor.

`/api/vector-stores` stays as a superset-compatible alias while the frontend
migrates — same three fields, marked deprecated in the OpenAPI description. It is
not removed here.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from tamtree_sdk import ExtensionManifest, extension_manifest_of
from tamtree_sdk.groups import (
    ENTRY_POINT_GROUPS,
    GROUP_EMBEDDING_PROVIDERS,
    GROUP_PLUGINS,
    GROUP_VECTOR_STORES,
    RESERVED_ENTRY_POINT_GROUPS,
)
from tamtree_sdk.tiers import SUPPORTED_TIERS

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.declarative_extensions import (
    DECLARATIVE_SPEC_MODELS,
    declarative_extension_rows,
)
from tamtree_server.declarative_ops import run_operation_once
from tamtree_server.plugins_api import disabled_plugins
from tamtree_server.settings import Settings
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["extensions_router", "family_group"]

extensions_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

# The URL-facing family name is the entry-point group without its prefix, so
# `tamtree.vector_stores` is `vector_stores`. One vocabulary, two spellings of
# the same thing — never a third list to keep in sync.
_PREFIX = "tamtree."
_FAMILIES: dict[str, str] = {
    group.removeprefix(_PREFIX): group
    for group in ENTRY_POINT_GROUPS
    if group not in RESERVED_ENTRY_POINT_GROUPS and group != GROUP_PLUGINS
}

# One list, two consumers: this endpoint validates rows through it, and H1's
# version check normalizes through it. A second copy here would be a family that
# gains the tier in one place and not the other.
_DECLARATIVE_SPECS = DECLARATIVE_SPEC_MODELS


def family_group(family: str) -> str:
    """The entry-point group a URL family name refers to."""
    group = _FAMILIES.get(family)
    if group is None:
        raise ApiError(
            404,
            "not_found",
            f"unknown extension family {family!r} (known: {sorted(_FAMILIES)})",
        )
    return group


class ExtensionOut(BaseModel):
    name: str
    family: str
    tier: str
    manifest: ExtensionManifest
    declared: bool = Field(
        description=(
            "False when the implementation declares no ExtensionManifest and the one "
            "above was synthesized from its registered name. An author reading the "
            "inventory can tell 'not yet declared' from 'declared minimally'."
        )
    )
    capabilities: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Family-specific facts the UI needs beyond the manifest — "
            "AdapterCapabilities for vector stores, `dim` for embedding providers. "
            "Absent where a family has none."
        ),
    )
    plugin: str | None = None
    enabled: bool = True


class ExtensionPage(BaseModel):
    items: list[ExtensionOut]


class ProbeRequest(BaseModel):
    config: dict[str, Any] = Field(default_factory=dict)
    credential_id: str | None = None


class ProbeResult(BaseModel):
    ok: bool
    detail: str = ""
    capabilities: dict[str, Any] | None = None
    # The declarative half (H4). A code-tier probe answers ok/detail and knows
    # nothing about records; a declarative one ran an actual operation, and the
    # records are the whole point — an author cannot tell a right `record_path`
    # from a wrong one without seeing what came back. All three are null for a
    # code-tier probe: additive and optional, so no existing caller breaks, but
    # the response *shape* did grow and pretending otherwise would make the
    # OpenAPI schema lie about it.
    status: int | None = Field(
        default=None, description="HTTP status of the probe request, when one was made."
    )
    sample_records: list[Any] | None = Field(
        default=None,
        description=(
            "Up to 5 records from the first page, size-capped. A trailing "
            '"...truncated" marker means the list was shortened.'
        ),
    )
    record_count_on_page: int | None = Field(
        default=None, description="How many records the first page actually yielded."
    )


def _synthesized(name: str, group: str) -> ExtensionManifest:
    """The minimal manifest for an implementation that declares none.

    It appears in the inventory rather than vanishing from it — an extension that
    predates the manifest is still installed and still usable, and hiding it
    would make the listing lie about what the instance has."""
    tiers = SUPPORTED_TIERS.get(group, frozenset({"code"}))
    return ExtensionManifest(
        name=name,
        display_name=name,
        tier="code" if "code" in tiers else next(iter(tiers)),
    )


def _capabilities(group: str, implementation: object) -> dict[str, Any] | None:
    if group == GROUP_VECTOR_STORES:
        capabilities = getattr(implementation, "capabilities", None)
        if capabilities is None:
            return None
        return {
            "native_hybrid": bool(getattr(capabilities, "native_hybrid", False)),
            "native_keyword": bool(getattr(capabilities, "native_keyword", False)),
        }
    if group == GROUP_EMBEDDING_PROVIDERS:
        dim = getattr(implementation, "dim", None)
        return None if dim is None else {"dim": int(dim)}
    return None


def _code_extensions(
    deps: V1Deps, group: str, family: str, *, disabled: set[str]
) -> list[ExtensionOut]:
    items: list[ExtensionOut] = []
    for name, implementation in sorted(deps.registry.families(group).items()):
        plugin = deps.registry.provider_plugin(group, name)
        # A disabled plugin's extensions do not appear at all, exactly as
        # `GET /v1/node-types` treats its nodes — the switch means "not available
        # here", and offering one in a picker that then refuses to save is worse
        # than not offering it.
        if plugin is not None and plugin in disabled:
            continue
        declared = extension_manifest_of(implementation)
        items.append(
            ExtensionOut(
                name=name,
                family=family,
                tier=declared.tier if declared is not None else "code",
                manifest=declared or _synthesized(name, group),
                declared=declared is not None,
                capabilities=_capabilities(group, implementation),
                plugin=plugin,
            )
        )
    return items


async def _declarative_extensions(
    deps: V1Deps, group: str, family: str, workspace_id: str
) -> list[ExtensionOut]:
    rows = await declarative_extension_rows(deps.db, workspace_id, group)
    model = _DECLARATIVE_SPECS.get(group)
    items: list[ExtensionOut] = []
    for name, spec in rows.items():
        manifest = _synthesized(name, group).model_copy(update={"tier": "declarative"})
        if model is not None:
            manifest = model.model_validate(spec).extension_manifest()
        items.append(
            ExtensionOut(
                name=name,
                family=family,
                tier="declarative",
                manifest=manifest,
                declared=model is not None,
                plugin=None,
            )
        )
    return items


@extensions_router.get("/extensions")
async def list_extensions(family: str, ctx: WorkspaceDep, deps: DepsDep) -> ExtensionPage:
    """Every extension in one family, both tiers, tier-labelled.

    Workspace-scoped: the declarative half comes from this workspace's rows, so
    another tenant's extensions are not listable here even by name."""
    group = family_group(family)
    disabled = await disabled_plugins(deps, ctx.workspace_id)
    items = _code_extensions(deps, group, family, disabled=disabled)
    known = {item.name for item in items}
    # Code wins a name clash (D-G5), so a shadowed declarative row is not listed
    # twice under one name — the listing shows what would actually resolve.
    items += [
        item
        for item in await _declarative_extensions(deps, group, family, ctx.workspace_id)
        if item.name not in known
    ]
    return ExtensionPage(items=sorted(items, key=lambda item: (item.tier, item.name)))


async def _declarative_spec(
    deps: V1Deps, group: str, family: str, name: str, workspace_id: str
) -> Any:
    """This workspace's declarative spec for `name`, validated, or a 404.

    Workspace-scoped by the same query the inventory uses, so another tenant's
    extension is not probeable here even by exact name."""
    model = DECLARATIVE_SPEC_MODELS.get(group)
    rows = await declarative_extension_rows(deps.db, workspace_id, group)
    raw = rows.get(name)
    if model is None or raw is None:
        raise ApiError(
            404,
            "not_found",
            f"{name!r} in family {family!r} does not offer a connection probe",
        )
    return model.model_validate(raw)


async def _resolve_probe_credential(
    deps: V1Deps, workspace_id: str, credential_id: str | None
) -> dict[str, str] | None:
    if not credential_id:
        return None
    host = deps.registry.host
    if host is None:
        raise ApiError(500, "internal", "this instance cannot resolve credentials")
    try:
        return await host.credential(workspace_id, credential_id)
    except KeyError as error:
        raise ApiError(
            422, "validation_error", f"credential {credential_id!r} not found"
        ) from error


async def _probe_declarative(
    deps: V1Deps, group: str, family: str, name: str, body: ProbeRequest, workspace_id: str
) -> ProbeResult:
    """Probe a declarative extension by *running its operation*, one page (D-H3).

    The declarative author is the one who needs this most and had it least: a
    code author has a REPL, a debugger and `tamtree plugin test`, while this one
    has a URL template, a pagination mode and a `record_path` dot-path, and — until
    now — no way to see a response. They get `record_path` wrong on the first try
    essentially always, and it used to surface days later as a confusing ingest
    failure on somebody else's instance.
    """
    spec = await _declarative_spec(deps, group, family, name, workspace_id)
    credential = await _resolve_probe_credential(deps, workspace_id, body.credential_id)
    if spec.operation.auth is not None and not credential:
        # G8's refusal, at the moment the author can still fix it: an `auth`
        # block with nothing bound would otherwise be sent unauthenticated and
        # come back as a 401 to work backwards from.
        raise ApiError(
            422,
            "validation_error",
            f"{name!r} authenticates, but no credential_id was supplied. Bind a "
            f"credential of type {[c.type for c in spec.credentials] or 'the source declares'}.",
        )
    outcome = await run_operation_once(
        spec.operation,
        params=dict(body.config),
        credential=credential,
        block_private=Settings().egress_block_private_effective(),
    )
    return ProbeResult(
        ok=outcome.ok,
        detail=outcome.detail or "",
        status=outcome.status,
        sample_records=outcome.records,
        record_count_on_page=outcome.record_count_on_page,
    )


@extensions_router.post("/extensions/{family}/{name}/probe")
async def probe_extension(
    family: str, name: str, body: ProbeRequest, ctx: WorkspaceDep, deps: DepsDep
) -> ProbeResult:
    """Validate a candidate connection **before** it is saved.

    The generic replacement for the per-vendor probe routes. A probe on an
    extension that does not declare `supports_probe` is a **404, not a silent
    success**: a green tick from a connection that was never tested is worse than
    no tick at all. Egress applies as it does anywhere else — probing is a normal
    call, not a bypass.

    Both tiers answer here (H4). Registry first, then this workspace's
    declarative rows — the same order and the same "code wins" precedence as the
    resolution point (D-G5), so what you probe is what would actually run.
    """
    group = family_group(family)
    implementation = deps.registry.families(group).get(name)
    if implementation is None:
        return await _probe_declarative(deps, group, family, name, body, ctx.workspace_id)
    manifest = None if implementation is None else extension_manifest_of(implementation)
    if implementation is None or manifest is None or not manifest.supports_probe:
        raise ApiError(
            404,
            "not_found",
            f"{name!r} in family {family!r} does not offer a connection probe",
        )
    credential: dict[str, str] | None = None
    if body.credential_id:
        host = deps.registry.host
        if host is None:
            raise ApiError(500, "internal", "this instance cannot resolve credentials")
        try:
            credential = await host.credential(ctx.workspace_id, body.credential_id)
        except KeyError as error:
            raise ApiError(
                422, "validation_error", f"credential {body.credential_id!r} not found"
            ) from error
    probe = getattr(implementation, "probe", None)
    if not callable(probe):  # pragma: no cover — refused at boot (`register`)
        raise ApiError(500, "internal", f"{name!r} declares supports_probe but has no probe()")
    result = await probe(dict(body.config), credential=credential)
    return ProbeResult.model_validate(result if isinstance(result, dict) else {"ok": bool(result)})
