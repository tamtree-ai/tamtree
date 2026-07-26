"""§17.8 the declarative tier's storage and its resolution point (D-G5).

Two tiers, **one** resolution point per family. `ServerIngestor` used to look a
source kind up in `registry.knowledge_sources()`; it now calls
`resolve_knowledge_source()`, which checks the registry first and then this
table, and returns one `ResolvedKnowledgeSource` handle either way. Nothing
downstream of that call knows or cares which tier it got — the property that lets
a family gain the declarative tier without disturbing its code tier.

**Code wins a name clash** (D-G5): an operator-installed plugin is a more
privileged, more deliberate act than a row of tenant data, so letting the row
shadow it would be a privilege inversion. The clash is always *surfaced* — a 422
on the resource write naming the conflicting plugin, and a boot warning for a row
that predates the plugin — and never silent.

Note the deliberate asymmetry with credential types (D-G6), where a clash is an
error rather than a precedence: there, both carriers are equally authoritative, so
there is no ordering to appeal to.
"""

import json
import logging
from collections.abc import AsyncIterator
from typing import Any, Protocol, runtime_checkable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.extensions import IngestContext, SourceDocument
from tamtree_sdk.groups import GROUP_KNOWLEDGE_SOURCES
from tamtree_sdk.http_client import SafeHttpClient
from tamtree_sdk.ids import uuid7
from tamtree_sdk.knowledge_source_spec import KnowledgeSourceSpec

logger = logging.getLogger(__name__)

__all__ = [
    "DeclarativeExtensionClash",
    "DeclarativeKnowledgeSource",
    "ResolvedKnowledgeSource",
    "declarative_extension_rows",
    "declarative_source_specs",
    "resolve_knowledge_source",
    "upsert_declarative_extension",
    "warn_on_shadowed_declarative_extensions",
]


@runtime_checkable
class ResolvedKnowledgeSource(Protocol):
    """What the resolution point returns, whichever tier answered.

    Deliberately narrower than `KnowledgeSource`: it declares `fetch` and not
    `kind`. The kind is the key you looked *up* by, never something the caller
    reads back — and declaring it here would be unsatisfiable by both tiers at
    once, since the Protocol types it `ClassVar` (one kind per class, true of the
    code tier) while a declarative source is one class serving many kinds.
    """

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]: ...


class DeclarativeExtensionClash(Exception):
    """A declarative extension names something a code plugin already provides."""

    def __init__(self, family: str, name: str, plugin: str) -> None:
        super().__init__(
            f"a code plugin already provides {name!r} for {family} "
            f"(from {plugin!r}); a declarative extension may not shadow it. "
            "Rename this resource, or uninstall the plugin."
        )
        self.family = family
        self.name = name
        self.plugin = plugin


# -- the declarative adapter ---------------------------------------------------


class DeclarativeKnowledgeSource:
    """A `KnowledgeSource` whose implementation is a spec, not a class.

    Satisfies the same Protocol the code tier does by delegating to the generic
    §17.3 runtime — so the resolution point returns one shape and the ingest
    pipeline is unaware there are two tiers at all.
    """

    def __init__(self, spec: KnowledgeSourceSpec, *, block_private: bool = True) -> None:
        self.spec = spec
        self.kind = spec.kind
        self.name = spec.kind
        self._block_private = block_private

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]:
        """Run the operation and yield one document per record.

        A coroutine *returning* an async iterator, never an async generator —
        `KnowledgeSourceContract` awaits this call, and the generator form would
        raise. The inner `generate` is where the iteration actually lives.
        """
        from tamtree_nodes.declarative import execute_operation

        params = dict(config)
        credential = await _resolve_credential(self.spec, params, ctx)
        client = SafeHttpClient(block_private=self._block_private)
        spec = self.spec

        async def generate() -> AsyncIterator[SourceDocument]:
            try:
                async for record in execute_operation(
                    spec.operation, params=params, credential=credential, http=client
                ):
                    yield await _record_to_document(record, spec, ctx)
            finally:
                await client.aclose()

        return generate()


async def _resolve_credential(
    spec: KnowledgeSourceSpec, params: dict[str, Any], ctx: IngestContext
) -> dict[str, str]:
    """The decrypted credential fields the operation's `auth` needs.

    A declarative source declares *which* credential type it needs; resolving one
    is the ingest context's job, and `IngestContext` v2 (G8) is where that landed.
    `credential_id` travels in the *document's own config* — that is where the
    binding a user made actually lives, and it is plumbing rather than a template
    param, so it is popped before the operation ever sees it.

    An `auth` block with nothing bound to it is refused here rather than sent
    unauthenticated: the request would fail at the vendor with a 401 the author
    has to work backwards from, and this says the actual thing that is wrong.
    """
    if spec.operation.auth is None:
        return {}
    credential_id = str(params.pop("credential_id", "") or "")
    if not credential_id:
        raise ValueError(
            f"{spec.kind}: this source authenticates, but the document's config binds no "
            "`credential_id`. Set one to a credential of type "
            f"{[c.type for c in spec.credentials] or 'the source declares'}."
        )
    return await ctx.credential(credential_id)


async def _record_to_document(
    record: Any, spec: KnowledgeSourceSpec, ctx: IngestContext
) -> SourceDocument:
    """Map a fetched record onto an indexable document via `spec.records`."""
    mapping = spec.records
    if not isinstance(record, dict):
        raise ValueError(
            f"{spec.kind}: expected an object per record, got {type(record).__name__} — "
            "check `operation.response.record_path`"
        )
    if mapping.id_key not in record:
        raise ValueError(
            f"{spec.kind}: record has no {mapping.id_key!r} field, so it cannot be "
            "identified stably across re-fetches — check `records.id_key`"
        )
    text_parts = [str(record[key]) for key in mapping.embed_keys if record.get(key) is not None]
    body = "\n\n".join(text_parts).encode("utf-8")
    content_ref = await ctx.put_object(body, "text/plain")
    metadata = {key: record[key] for key in mapping.metadata_keys if key in record}
    metadata["record_id"] = str(record[mapping.id_key])
    uri = str(record.get(mapping.uri_key) or "") if mapping.uri_key else ""
    return SourceDocument(
        uri=uri or f"{spec.kind}:{record[mapping.id_key]}",
        mime_type="text/plain",
        content_ref=content_ref,
        metadata=metadata,
    )


# -- storage -------------------------------------------------------------------


async def declarative_extension_rows(
    engine: AsyncEngine, workspace_id: str, family: str
) -> dict[str, dict[str, Any]]:
    """Raw `(name -> spec)` for one family in one workspace.

    Family-agnostic on purpose: the inventory (G9) lists every family through
    one query, and validating each spec against its family's model is the
    caller's job — a row for a family this build does not know about must still
    be listable rather than crash the page."""
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        rows = (
            await conn.execute(
                text(
                    "SELECT name, spec FROM declarative_extensions"
                    " WHERE workspace_id = :ws AND family = :family ORDER BY name"
                ),
                {"ws": workspace_id, "family": family},
            )
        ).all()
    return {
        str(row.name): (row.spec if isinstance(row.spec, dict) else json.loads(row.spec))
        for row in rows
    }


async def declarative_source_specs(
    engine: AsyncEngine, workspace_id: str
) -> dict[str, KnowledgeSourceSpec]:
    """Every declarative knowledge source installed in this workspace."""
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        rows = (
            await conn.execute(
                text(
                    "SELECT name, spec FROM declarative_extensions"
                    " WHERE workspace_id = :ws AND family = :family ORDER BY name"
                ),
                {"ws": workspace_id, "family": GROUP_KNOWLEDGE_SOURCES},
            )
        ).all()
    specs: dict[str, KnowledgeSourceSpec] = {}
    for row in rows:
        raw = row.spec if isinstance(row.spec, dict) else json.loads(row.spec)
        specs[str(row.name)] = KnowledgeSourceSpec.model_validate(raw)
    return specs


async def upsert_declarative_extension(
    conn: Any,
    *,
    workspace_id: str,
    family: str,
    name: str,
    spec: dict[str, Any],
    registry: PluginRegistry | None = None,
    managed_by: str | None = None,
) -> str:
    """Write one declarative extension, refusing a clash with a code plugin.

    Checked here rather than by a database constraint because the registry is not
    visible from one — and refused on the *write* so the author learns at install
    time, which is the only moment they can still rename it.
    """
    if registry is not None:
        owner = _code_plugin_for(registry, family, name)
        if owner is not None:
            raise DeclarativeExtensionClash(family, name, owner)
    extension_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO declarative_extensions"
            " (id, workspace_id, family, name, spec, managed_by)"
            " VALUES (:id, :ws, :family, :name, CAST(:spec AS jsonb), :managed_by)"
            " ON CONFLICT (workspace_id, family, name) DO UPDATE"
            " SET spec = EXCLUDED.spec, managed_by = EXCLUDED.managed_by,"
            "     updated_at = now()"
            " RETURNING id"
        ),
        {
            "id": extension_id,
            "ws": workspace_id,
            "family": family,
            "name": name,
            "spec": json.dumps(spec),
            "managed_by": managed_by,
        },
    )
    return extension_id


def _code_plugin_for(registry: PluginRegistry, family: str, name: str) -> str | None:
    """The plugin providing `name` in `family`, if the code tier already has it."""
    if family == GROUP_KNOWLEDGE_SOURCES and name in registry.knowledge_sources():
        # `provider_plugin` rather than a guess from the module path: this name
        # goes into a message telling someone which plugin to uninstall.
        return registry.provider_plugin(family, name) or "an installed plugin"
    return None


# -- resolution (the single point, D-G5) ---------------------------------------


async def resolve_knowledge_source(
    registry: PluginRegistry,
    *,
    workspace_id: str,
    kind: str,
    engine: AsyncEngine | None = None,
    block_private: bool = True,
) -> ResolvedKnowledgeSource:
    """The one lookup for a knowledge source, across both tiers.

    Registry first, then this workspace's declarative rows. `engine` is optional
    so a caller with no database (tests, ephemeral contexts) still resolves the
    code tier — the declarative half is simply absent there rather than an error.
    """
    code_source = registry.knowledge_sources().get(kind)
    if code_source is not None:
        return code_source
    if engine is not None:
        spec = (await declarative_source_specs(engine, workspace_id)).get(kind)
        if spec is not None:
            return DeclarativeKnowledgeSource(spec, block_private=block_private)
    raise KeyError(f"no knowledge source for kind {kind!r}")


async def warn_on_shadowed_declarative_extensions(
    engine: AsyncEngine, registry: PluginRegistry, workspace_id: str
) -> list[str]:
    """Log every declarative row a code plugin now shadows, and return them.

    The write-time check cannot catch a plugin installed *after* the row, and
    silently changing which implementation a workspace gets is exactly the kind of
    surprise D-G5 exists to prevent. Warn rather than fail: refusing the boot
    would let one workspace's data stop the whole instance.
    """
    shadowed: list[str] = []
    for name in await declarative_source_specs(engine, workspace_id):
        owner = _code_plugin_for(registry, GROUP_KNOWLEDGE_SOURCES, name)
        if owner is not None:
            shadowed.append(name)
            logger.warning(
                "declarative knowledge source %r in workspace %s is shadowed by the code "
                "plugin %r, which takes precedence (D-G5). Rename the resource or uninstall "
                "the plugin.",
                name,
                workspace_id,
                owner,
            )
    return shadowed
