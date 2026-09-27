"""§17.3 Asset library seam — the node-facing `AssetStore` (P14 Phase 1).

`ctx.assets` is how a node reaches the workspace Asset Library: `Save Asset`
persists bytes into a durable, listable, cross-run object (`AssetInfo`);
`Load Asset` resolves one back (by id or name); `List Asset` filters them. The
engine binds a concrete store per run; nodes never import the engine or the
server (they reach the library only through this Protocol), so `AssetInfo` is
plain frozen data mirroring the `assets` row — the node never sees a DB or
server type.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol, runtime_checkable

from tamtree_plugin_sdk.items import BinaryRef

AssetSource = Literal["uploaded", "generated"]

# The asset `kind` vocabulary + auto-detector, defined once here (the layer all
# three consumers may import): the engine `DbAssetStore`, the `Save/List Asset`
# nodes, and the testing `FakeAssetStore` all key on these instead of keeping
# their own copies (K1). The migration-0042 CHECK constraint mirrors the tuple
# in SQL — keep the two in sync when the vocabulary changes.
ASSET_KINDS = ("image", "video", "audio", "font", "logo", "banner", "other")


def detect_kind(mime_type: str) -> str:
    """Auto-detect `kind` from a MIME type. `logo`/`banner` are semantic (not
    MIME-derivable), so auto-detect never yields them — a caller sets those
    explicitly; everything unrecognized is `other`."""
    top, _, sub = mime_type.lower().partition("/")
    if top in {"image", "video", "audio"}:
        return top
    if top == "font" or "font" in sub or sub == "vnd.ms-fontobject":
        return "font"
    return "other"


def content_key(storage_key: str) -> str:
    """The dereferenceable object key for an asset's bytes: one segment deeper
    than the row's per-asset `storage_key` prefix. The single definition of the
    `{storage_key}/content` layout (K2) — `AssetInfo.content_storage_key` and
    the engine both delegate here."""
    return f"{storage_key}/content"


@dataclass(frozen=True)
class AssetInfo:
    """One Asset Library row as plain data — the node-facing mirror of the
    server's `AssetRecord`. `source` is derived (an uploaded asset has no
    creating run, a generated one does); `content_storage_key` is the
    dereferenceable object key for the bytes (what a `BinaryRef` points at),
    *not* the row's `storage_key` prefix."""

    id: str
    workspace_id: str
    name: str
    kind: str
    mime_type: str
    size_bytes: int
    storage_key: str
    content_hash: str | None
    created_by_run_id: str | None
    created_at: datetime
    updated_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)
    collection_id: str | None = None
    # Transient per-call outcome, not a stored column: True only when `save`
    # returned an existing asset via content-hash dedupe instead of storing new
    # bytes (`resolve`/`list` always leave it False). Excluded from equality so
    # a `save` result still compares equal to the same row read back.
    deduped: bool = field(default=False, compare=False)

    @property
    def source(self) -> AssetSource:
        return "generated" if self.created_by_run_id else "uploaded"

    @property
    def content_storage_key(self) -> str:
        return content_key(self.storage_key)


@runtime_checkable
class AssetStore(Protocol):
    """What `ctx.assets` exposes (§17.3). Bound to one workspace (and, for
    `save`, one run) by the engine; every call is tenant-scoped, so a node
    can never reach another workspace's library."""

    async def save(
        self,
        *,
        data: bytes | BinaryRef,
        name: str,
        mime_type: str,
        kind: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AssetInfo:
        """Graduate bytes into the library, immutably. `data` is raw bytes or
        a `BinaryRef` the store dereferences itself. `kind` auto-detects from
        `mime_type` when omitted. Identical bytes already in the workspace
        resolve to the existing asset (content-hash dedupe, `deduped=True` on
        the result) with any new `metadata.tags` merged into it, so generation
        retries never duplicate. The created asset is stamped with the run
        that produced it (`source == "generated"`)."""
        ...

    async def resolve(
        self, *, asset_id: str | None = None, name: str | None = None
    ) -> AssetInfo | None:
        """Look one asset up by id, else by exact name (the most recent). None
        when nothing matches in this workspace."""
        ...

    async def list(
        self,
        *,
        kind: str | None = None,
        source: AssetSource | None = None,
        tags: Sequence[str] | None = None,
        name_query: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AssetInfo]:
        """Filtered listing, newest first. `tags` match `metadata.tags`
        containment (all supplied tags must be present)."""
        ...
