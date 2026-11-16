"""P14 Phase 1 — `DbAssetStore` (the `ctx.assets` seam) against real Postgres,
under the worker role (`tamtree_engine`, INSERT + SELECT only, migration 0044).

Exercises the node-facing surface end to end: `save` writes the row + object
under the RLS tenant fence and stamps `created_by_run_id`; `resolve`/`list`
read it back; content-hash dedupe collapses identical bytes; a `BinaryRef`
input is dereferenced through the workspace object store; and the tenant fence
holds (one workspace never sees another's library). Lives in the server tests
because the RLS DB fixtures (`engine_role_engine`, `admin_engine`) do.
"""

import functools
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import DbAssetStore, WorkspaceObjectStore, gc_orphan_objects
from tamtree_engine.assets import (
    expire_assets,
    finished_run_ids,
    live_asset_keys,
    sweep_asset_trash,
)
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_plugin_sdk import BinaryRef


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    workspace_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": workspace_id, "slug": f"assets-{workspace_id[:8]}"},
        )
    # A real run to save under: `run_assets` (engine API D1) FKs `runs`.
    await _seed_run(admin_engine, workspace_id, _run_for(workspace_id))
    return workspace_id


async def _seed_run(admin_engine: AsyncEngine, workspace_id: str, run_id: str) -> str:
    flow_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, :name)"),
            {"id": flow_id, "ws": workspace_id, "name": f"assets flow-{flow_id[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, status, trigger_type)"
                " VALUES (:id, :ws, :flow, 'running', 'api')"
            ),
            {"id": run_id, "ws": workspace_id, "flow": flow_id},
        )
    return run_id


def _run_for(workspace_id: str) -> str:
    """The run `_seed_workspace` created for this workspace."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"asset-store-run/{workspace_id}"))


_SEEDED_RUN = "seeded"


def _store(
    engine_role_engine: AsyncEngine,
    object_store: InMemoryObjectStore,
    workspace_id: str,
    *,
    run_id: str | None = _SEEDED_RUN,
) -> DbAssetStore:
    return DbAssetStore(
        connect=engine_role_engine.begin,
        object_store=WorkspaceObjectStore(object_store, workspace_id),
        workspace_id=workspace_id,
        run_id=_run_for(workspace_id) if run_id == _SEEDED_RUN else run_id,
    )


async def test_save_resolve_and_content_bytes(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)

    info = await store.save(
        data=b"logo-bytes",
        name="logo",
        mime_type="image/png",
        metadata={"tags": ["brand"]},
    )
    assert info.kind == "image"  # auto-detected from the MIME type
    assert info.source == "generated"  # stamped with the run id
    assert info.created_by_run_id == _run_for(ws)

    # Bytes live at the content key (one segment past the row prefix).
    ws_store = WorkspaceObjectStore(object_store, ws)
    assert await ws_store.get_bytes(info.content_storage_key) == b"logo-bytes"

    by_id = await store.resolve(asset_id=info.id)
    by_name = await store.resolve(name="logo")
    assert by_id is not None and by_id.id == info.id
    assert by_name is not None and by_name.id == info.id
    assert await store.resolve(asset_id=str(uuid.uuid4())) is None


async def test_save_from_binary_ref_and_dedupe(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    ws_store = WorkspaceObjectStore(object_store, ws)
    store = _store(engine_role_engine, object_store, ws)

    # A `BinaryRef` pointing at already-stored run bytes is dereferenced.
    key = f"ws/{ws}/binary/bin-1"
    await ws_store.put_bytes(key, b"clip")
    ref = BinaryRef(id="bin-1", mime_type="video/mp4", size_bytes=4, storage_key=key)
    first = await store.save(data=ref, name="intro", mime_type="video/mp4")
    assert first.kind == "video"

    # Identical bytes collapse to the existing asset (content-hash dedupe).
    again = await store.save(data=b"clip", name="intro-copy", mime_type="video/mp4")
    assert again.id == first.id


async def test_every_save_links_its_run_even_when_deduped(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """Engine API D1: `run_assets` records every run that saved an asset. A
    second run whose bytes dedupe onto the first run's row is linked as well,
    though `created_by_run_id` still names only the first."""
    ws = await _seed_workspace(admin_engine)
    replay = await _seed_run(admin_engine, ws, str(uuid.uuid4()))
    object_store = InMemoryObjectStore()

    first = await _store(engine_role_engine, object_store, ws).save(
        data=b"render", name="final.mp4", mime_type="video/mp4"
    )
    again = await _store(engine_role_engine, object_store, ws, run_id=replay).save(
        data=b"render", name="final.mp4", mime_type="video/mp4"
    )
    assert again.id == first.id and again.deduped is True
    assert again.created_by_run_id == _run_for(ws)

    async with admin_engine.begin() as conn:
        links = (
            await conn.execute(
                text("SELECT run_id::text FROM run_assets WHERE asset_id = :id"),
                {"id": first.id},
            )
        ).scalars()
        assert set(links) == {_run_for(ws), replay}


async def test_dedupe_merges_new_tags_and_flags_deduped(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    # R7: a dedupe hit must not silently discard the new call's tags — it
    # set-unions them into the existing row (engine-role column-scoped UPDATE,
    # migration 0045) so a re-save that adds a tag is still findable by it.
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)

    first = await store.save(
        data=b"pitch", name="pitch", mime_type="text/plain", metadata={"tags": ["draft"]}
    )
    assert first.deduped is False  # a fresh save is never a dedupe hit

    again = await store.save(
        data=b"pitch", name="ignored", mime_type="text/plain", metadata={"tags": ["approved"]}
    )
    assert again.id == first.id
    assert again.deduped is True
    assert again.name == "pitch"  # name/kind stay put — the bytes are immutable
    assert set(again.metadata.get("tags", [])) == {"draft", "approved"}

    # The merged tag is now findable via List-by-tag — the exact miss R7 fixes.
    assert [a.id for a in await store.list(tags=["approved"])] == [first.id]
    assert [a.id for a in await store.list(tags=["draft"])] == [first.id]

    # A re-save that adds no new tag stays deduped but skips the needless UPDATE.
    third = await store.save(data=b"pitch", name="x", mime_type="text/plain")
    assert third.deduped is True and third.id == first.id


class _FailingObjectStore(InMemoryObjectStore):
    """An object store whose `put_bytes` fails, to exercise the write-path
    orphan guard (R8): the row INSERT must roll back with the transaction."""

    async def put_bytes(self, key: str, data: bytes) -> None:
        raise RuntimeError("backend down")


async def test_row_not_persisted_when_put_bytes_fails(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    # R8: bytes are stored after the row INSERT, inside one transaction, so a
    # `put_bytes` failure rolls the row back — never a committed row pointing at
    # absent bytes.
    ws = await _seed_workspace(admin_engine)
    store = _store(engine_role_engine, _FailingObjectStore(), ws)

    with pytest.raises(RuntimeError, match="backend down"):
        await store.save(data=b"doomed", name="doomed", mime_type="text/plain")

    # A fresh store (working backend) sees no row — the INSERT rolled back.
    verify = _store(engine_role_engine, InMemoryObjectStore(), ws)
    assert await verify.list() == []
    assert await verify.resolve(name="doomed") is None


async def test_list_filters(engine_role_engine: AsyncEngine, admin_engine: AsyncEngine) -> None:
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)
    await store.save(data=b"img", name="pic", mime_type="image/png", metadata={"tags": ["promo"]})
    await store.save(data=b"doc", name="notes", mime_type="text/plain")
    # An uploaded asset (no run) to exercise the source filter.
    uploaded = _store(engine_role_engine, object_store, ws, run_id=None)
    await uploaded.save(data=b"brand", name="brandbook", mime_type="application/pdf")

    assert [a.name for a in await store.list(kind="image")] == ["pic"]
    assert [a.name for a in await store.list(tags=["promo"])] == ["pic"]
    assert [a.name for a in await store.list(name_query="not")] == ["notes"]
    assert [a.name for a in await store.list(source="uploaded")] == ["brandbook"]
    generated = {a.name for a in await store.list(source="generated")}
    assert generated == {"pic", "notes"}


async def test_tenant_isolation(engine_role_engine: AsyncEngine, admin_engine: AsyncEngine) -> None:
    ws_a = await _seed_workspace(admin_engine)
    ws_b = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store_a = _store(engine_role_engine, object_store, ws_a)
    store_b = _store(engine_role_engine, object_store, ws_b)

    info = await store_a.save(data=b"a-only", name="secret", mime_type="text/plain")
    # RLS fences B out entirely — it cannot resolve or list A's asset.
    assert await store_b.resolve(asset_id=info.id) is None
    assert await store_b.resolve(name="secret") is None
    assert await store_b.list() == []
    # A still sees it.
    assert (await store_a.resolve(asset_id=info.id)) is not None


async def test_live_asset_keys_is_tenant_scoped(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """AD1.1: the orphan sweep's row check runs under the asked workspace's
    RLS, so a row in one workspace never keeps another's bytes alive."""
    ws_a = await _seed_workspace(admin_engine)
    ws_b = await _seed_workspace(admin_engine)
    store_a = _store(engine_role_engine, InMemoryObjectStore(), ws_a)
    info = await store_a.save(data=b"kept", name="kept", mime_type="text/plain")
    key = f"ws/{ws_a}/assets/{info.id}"
    gone = f"ws/{ws_a}/assets/{uuid.uuid4()}"

    assert await live_asset_keys(engine_role_engine.begin, ws_a, [key, gone]) == {key}
    assert await live_asset_keys(engine_role_engine.begin, ws_b, [key]) == set()
    assert await live_asset_keys(engine_role_engine.begin, ws_a, []) == set()


async def test_orphan_sweep_drops_rowless_asset_bytes_only(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """AD1.3 end to end: bytes whose row was deleted are swept; a live asset's
    bytes and a just-written orphan are kept."""
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)
    live = await store.save(data=b"live", name="live", mime_type="text/plain")
    orphan = f"ws/{ws}/assets/{uuid.uuid4()}"
    young = f"ws/{ws}/assets/{uuid.uuid4()}"
    await object_store.put_bytes(f"{orphan}/content", b"orphan")
    await object_store.put_bytes(f"{young}/content", b"young")
    now = datetime.now(UTC)
    object_store.set_mtime(live.content_storage_key, now - timedelta(days=3))
    object_store.set_mtime(f"{orphan}/content", now - timedelta(days=3))
    object_store.set_mtime(f"{young}/content", now - timedelta(hours=1))

    counts = await gc_orphan_objects(
        object_store,
        now=now,
        ttl=timedelta(days=30),
        live_asset_keys=functools.partial(live_asset_keys, engine_role_engine.begin),
    )

    assert counts.assets == 1
    assert await object_store.get_bytes(f"{orphan}/content") is None
    assert await object_store.get_bytes(f"{young}/content") == b"young"
    assert await object_store.get_bytes(live.content_storage_key) == b"live"


async def test_finished_run_ids_skips_live_and_parked_runs(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """AD2.3: only a run finished before the cutoff (or with no row) may lose
    its run-scoped scratch; a running or parked run never does."""
    ws = await _seed_workspace(admin_engine)
    running = _run_for(ws)
    parked = await _seed_run(admin_engine, ws, str(uuid.uuid4()))
    done = await _seed_run(admin_engine, ws, str(uuid.uuid4()))
    recent = await _seed_run(admin_engine, ws, str(uuid.uuid4()))
    gone = str(uuid.uuid4())
    now = datetime.now(UTC)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE runs SET status = 'awaiting_human', created_at = :t WHERE id = :id"),
            {"id": parked, "t": now - timedelta(days=90)},
        )
        await conn.execute(
            text("UPDATE runs SET status = 'succeeded', completed_at = :t WHERE id = :id"),
            {"id": done, "t": now - timedelta(days=40)},
        )
        await conn.execute(
            text("UPDATE runs SET status = 'failed', completed_at = :t WHERE id = :id"),
            {"id": recent, "t": now - timedelta(days=2)},
        )

    found = await finished_run_ids(
        engine_role_engine.begin,
        ws,
        [running, parked, done, recent, gone, "not-a-uuid"],
        now - timedelta(days=30),
    )

    assert found == {done, gone}


async def test_dedupe_hit_bumps_last_used_and_skips_the_trash(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    store = _store(engine_role_engine, InMemoryObjectStore(), ws)
    first = await store.save(data=b"clip", name="clip", mime_type="video/mp4")
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE assets SET last_used_at = now() - interval '10 days' WHERE id = :id"),
            {"id": first.id},
        )

    hit = await store.save(data=b"clip", name="clip", mime_type="video/mp4")
    assert hit.id == first.id and hit.deduped
    async with admin_engine.begin() as conn:
        used = (
            await conn.execute(
                text(
                    "SELECT last_used_at > now() - interval '1 minute' FROM assets WHERE id = :id"
                ),
                {"id": first.id},
            )
        ).scalar_one()
        assert used
        await conn.execute(
            text("UPDATE assets SET deleted_at = now() WHERE id = :id"), {"id": first.id}
        )

    fresh = await store.save(data=b"clip", name="clip", mime_type="video/mp4")
    assert fresh.id != first.id and not fresh.deduped
    # Load Asset by name never resolves to the trashed row either.
    assert (await store.resolve(name="clip")).id == fresh.id  # type: ignore[union-attr]


async def test_trash_sweep_retains_then_purges(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """AD3.4 + AD4.2: with retention on, a stale run output goes to the trash
    (uploads and `keep`-tagged outputs never do); a row trashed past the window
    is deleted with its bytes; a live row is never deleted."""
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)
    stale = await store.save(data=b"stale", name="stale", mime_type="text/plain")
    kept = await store.save(
        data=b"kept", name="kept", mime_type="text/plain", metadata={"tags": ["keep"]}
    )
    old_trash = await store.save(data=b"old", name="old", mime_type="text/plain")
    fresh = await store.save(data=b"fresh", name="fresh", mime_type="text/plain")
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE workspaces SET settings = settings || '{\"asset_retention_days\": 7}'"
                " WHERE id = :ws"
            ),
            {"ws": ws},
        )
        await conn.execute(
            text(
                "UPDATE assets SET last_used_at = now() - interval '30 days'"
                " WHERE id = ANY(CAST(:ids AS uuid[]))"
            ),
            {"ids": [stale.id, kept.id]},
        )
        await conn.execute(
            text("UPDATE assets SET deleted_at = now() - interval '40 days' WHERE id = :id"),
            {"id": old_trash.id},
        )
        upload = str(uuid.uuid4())
        await conn.execute(
            text(
                "INSERT INTO assets (id, workspace_id, name, kind, mime_type, size_bytes,"
                " storage_key, last_used_at) VALUES (:id, :ws, 'brand', 'image', 'image/png', 1,"
                " :key, now() - interval '400 days')"
            ),
            {"id": upload, "ws": ws, "key": f"ws/{ws}/assets/{upload}"},
        )

    sweep = await sweep_asset_trash(
        engine_role_engine.begin,
        object_store,
        now=datetime.now(UTC),
        trash_window=timedelta(days=30),
    )

    assert sweep.trashed >= 1 and sweep.purged >= 1
    async with admin_engine.begin() as conn:
        rows = {
            str(r.id): r.deleted_at
            for r in await conn.execute(
                text("SELECT id, deleted_at FROM assets WHERE workspace_id = :ws"), {"ws": ws}
            )
        }
    assert rows[stale.id] is not None  # moved to the trash
    assert rows[kept.id] is None and rows[upload] is None and rows[fresh.id] is None
    assert old_trash.id not in rows  # purged
    assert await object_store.get_bytes(old_trash.content_storage_key) is None
    assert await object_store.get_bytes(stale.content_storage_key) == b"stale"


async def test_engine_role_cannot_delete_a_live_asset(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    store = _store(engine_role_engine, InMemoryObjectStore(), ws)
    info = await store.save(data=b"live", name="live", mime_type="text/plain")
    async with engine_role_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        deleted = await conn.execute(text("DELETE FROM assets WHERE id = :id"), {"id": info.id})
        assert deleted.rowcount == 0


async def test_expiry_sweep_trashes_past_due_assets_only(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """H1: an asset past `expires_at` moves to the trash (bytes kept for the
    purge); one still inside its time, and one with no expiry, stay."""
    ws = await _seed_workspace(admin_engine)
    object_store = InMemoryObjectStore()
    store = _store(engine_role_engine, object_store, ws)
    due = await store.save(data=b"due", name="due", mime_type="text/plain")
    later = await store.save(data=b"later", name="later", mime_type="text/plain")
    forever = await store.save(data=b"forever", name="forever", mime_type="text/plain")
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE assets SET expires_at = now() - interval '1 minute' WHERE id = :id"),
            {"id": due.id},
        )
        await conn.execute(
            text("UPDATE assets SET expires_at = now() + interval '1 hour' WHERE id = :id"),
            {"id": later.id},
        )

    expired = await expire_assets(engine_role_engine.begin, now=datetime.now(UTC))

    assert expired >= 1
    async with admin_engine.begin() as conn:
        rows = {
            str(r.id): r.deleted_at
            for r in await conn.execute(
                text("SELECT id, deleted_at FROM assets WHERE workspace_id = :ws"), {"ws": ws}
            )
        }
    assert rows[due.id] is not None
    assert rows[later.id] is None and rows[forever.id] is None
    assert await object_store.get_bytes(due.content_storage_key) == b"due"
