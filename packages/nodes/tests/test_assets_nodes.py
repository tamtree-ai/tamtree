"""P14 Phase 1 asset nodes — Save / Load / List Asset.

Exercised over the in-memory `FakeAssetStore` (`ctx.assets`): Save graduates an
item's binary into the library (one asset per attachment, content-hash deduped),
Load resolves one back as a `BinaryRef` the same context can read, and List
fans a filtered listing out to one item per asset.
"""

from datetime import UTC, datetime

import pytest
from tamtree_nodes import ListAssetsNode, LoadAssetNode, SaveAssetNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import AssetInfo, BinaryRef, Item
from tamtree_plugin_sdk.testing import NodeContract
from tamtree_plugin_sdk.testing.fakes import FakeAssetStore, FakeExecutionContext

from ._contract import assert_matches_declaration


def _ctx_with_binaries(
    *binaries: tuple[str, bytes, str, str], **kwargs: object
) -> tuple[FakeExecutionContext, Item]:
    """A context whose input item carries the given attachments, with the bytes
    pre-loaded into the shared binary store so `Save Asset` can read them."""
    item_binary: dict[str, BinaryRef] = {}
    ctx = FakeExecutionContext(inputs={"main": []}, **kwargs)  # type: ignore[arg-type]
    for key, data, mime, file_name in binaries:
        ref = BinaryRef(
            id=f"bin_{key}",
            file_name=file_name,
            mime_type=mime,
            size_bytes=len(data),
            storage_key=f"ws/ws_test/binary/bin_{key}",
        )
        ctx._binaries[ref.storage_key] = data  # what put_binary would have written
        item_binary[key] = ref
    item = Item.model_validate({"json": {}, "binary": item_binary})
    ctx._inputs = {"main": [item]}
    return ctx, item


def _seed_asset(
    store: FakeAssetStore, *, name: str, kind: str, data: bytes, mime: str
) -> AssetInfo:
    now = datetime.now(UTC)
    idx = len(store._assets)
    info = AssetInfo(
        id=f"asset_{idx}",
        workspace_id="ws_test",
        name=name,
        kind=kind,
        mime_type=mime,
        size_bytes=len(data),
        storage_key=f"ws/ws_test/assets/asset_{idx}",
        content_hash=f"hash_{idx}",
        created_by_run_id="run_test",
        created_at=now,
        updated_at=now,
        metadata={},
    )
    store._seed(info, data)
    return info


# -- Save Asset ---------------------------------------------------------------


async def test_save_asset_persists_each_binary() -> None:
    ctx, _ = _ctx_with_binaries(
        ("logo", b"logo-bytes", "image/png", "logo.png"),
        ("clip", b"clip-bytes", "video/mp4", "intro.mp4"),
        params={"kind": "auto", "metadata": {"tags": ["brand"]}},
    )
    out = await SaveAssetNode().execute(ctx)
    names = {i.json_["name"]: i.json_ for i in out["main"]}
    assert set(names) == {"logo.png", "intro.mp4"}
    assert names["logo.png"]["kind"] == "image"  # auto-detected
    assert names["intro.mp4"]["kind"] == "video"
    assert names["logo.png"]["source"] == "generated"
    assert names["logo.png"]["metadata"] == {"tags": ["brand"]}
    assert_matches_declaration(SaveAssetNode, out)
    # The bytes are now dereferenceable at the asset's content key.
    resolved = await ctx.assets.resolve(name="logo.png")
    assert resolved is not None
    assert (
        await ctx.get_binary(
            BinaryRef(
                id=resolved.id,
                mime_type=resolved.mime_type,
                size_bytes=resolved.size_bytes,
                storage_key=resolved.content_storage_key,
            )
        )
        == b"logo-bytes"
    )


async def test_save_asset_uses_name_template_and_kind_override() -> None:
    ctx, _ = _ctx_with_binaries(
        ("data", b"raw", "application/octet-stream", "file.bin"),
        params={"name": "Brand Logo", "kind": "logo"},
    )
    out = await SaveAssetNode().execute(ctx)
    assert [i.json_["name"] for i in out["main"]] == ["Brand Logo"]
    assert out["main"][0].json_["kind"] == "logo"  # explicit override, not auto


async def test_save_asset_dedupes_identical_bytes() -> None:
    ctx, _ = _ctx_with_binaries(
        ("a", b"same", "text/plain", "a.txt"),
        ("b", b"same", "text/plain", "b.txt"),
        params={"kind": "auto"},
    )
    out = await SaveAssetNode().execute(ctx)
    ids = {i.json_["id"] for i in out["main"]}
    assert len(ids) == 1  # identical bytes collapse to one asset


async def test_save_asset_emits_deduped_flag() -> None:
    # A fresh save is not deduped; re-saving identical bytes is (R7).
    ctx, _ = _ctx_with_binaries(("a", b"dup", "text/plain", "a.txt"))
    first = await SaveAssetNode().execute(ctx)
    assert first["main"][0].json_["deduped"] is False

    # A second item with identical bytes, same context/store → dedupe hit.
    ref = BinaryRef(
        id="bin_b",
        file_name="b.txt",
        mime_type="text/plain",
        size_bytes=3,
        storage_key="ws/ws_test/binary/bin_b",
    )
    ctx._binaries[ref.storage_key] = b"dup"
    ctx._inputs = {"main": [Item.model_validate({"json": {}, "binary": {"b": ref}})]}
    second = await SaveAssetNode().execute(ctx)
    assert second["main"][0].json_["deduped"] is True
    assert second["main"][0].json_["id"] == first["main"][0].json_["id"]


async def test_save_asset_skips_items_without_binaries() -> None:
    ctx = NodeTestContext(inputs={"main": [Item.model_validate({"json": {"a": 1}})]})
    out = await SaveAssetNode().execute(ctx)
    assert out == {"main": []}


# -- Load Asset ---------------------------------------------------------------


async def test_load_asset_by_id_attaches_binary_ref() -> None:
    ctx = FakeExecutionContext(params={"asset_id": "asset_0", "binary_property": "file"})
    seeded = _seed_asset(ctx.assets, name="logo", kind="image", data=b"png", mime="image/png")
    out = await LoadAssetNode().execute(ctx)
    assert len(out["main"]) == 1
    item = out["main"][0]
    assert item.json_["id"] == seeded.id
    assert item.binary is not None
    ref = item.binary["file"]
    assert_matches_declaration(LoadAssetNode, out)
    assert ref.storage_key == seeded.content_storage_key
    assert await ctx.get_binary(ref) == b"png"


async def test_load_asset_by_name_resolves_latest() -> None:
    ctx = FakeExecutionContext(params={"name": "brand"})
    _seed_asset(ctx.assets, name="brand", kind="image", data=b"v1", mime="image/png")
    latest = _seed_asset(ctx.assets, name="brand", kind="image", data=b"v2", mime="image/png")
    out = await LoadAssetNode().execute(ctx)
    assert out["main"][0].json_["id"] == latest.id  # most recent same-name wins
    assert out["main"][0].binary is not None
    assert await ctx.get_binary(out["main"][0].binary["data"]) == b"v2"


async def test_load_asset_missing_raises() -> None:
    ctx = FakeExecutionContext(params={"asset_id": "nope"})
    try:
        await LoadAssetNode().execute(ctx)
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError for an unresolved asset")


async def test_load_asset_without_id_or_name_raises() -> None:
    ctx = FakeExecutionContext(params={})
    try:
        await LoadAssetNode().execute(ctx)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError when neither id nor name is given")


# -- List Assets --------------------------------------------------------------


async def test_list_assets_filters_by_kind_and_tags() -> None:
    ctx = FakeExecutionContext(params={"kind": "image"})
    _seed_asset(ctx.assets, name="pic", kind="image", data=b"i", mime="image/png")
    _seed_asset(ctx.assets, name="notes", kind="other", data=b"n", mime="text/plain")
    out = await ListAssetsNode().execute(ctx)
    assert [i.json_["name"] for i in out["main"]] == ["pic"]
    assert_matches_declaration(ListAssetsNode, out)


async def test_list_assets_any_type_returns_all_newest_first() -> None:
    ctx = FakeExecutionContext(params={"kind": "auto", "source": "any"})
    _seed_asset(ctx.assets, name="one", kind="image", data=b"1", mime="image/png")
    _seed_asset(ctx.assets, name="two", kind="other", data=b"2", mime="text/plain")
    out = await ListAssetsNode().execute(ctx)
    assert [i.json_["name"] for i in out["main"]] == ["two", "one"]


async def test_list_assets_rejects_zero_limit() -> None:
    # R6: limit=0 is falsy — it must error, not silently become the 100 default.
    ctx = FakeExecutionContext(params={"limit": 0})
    with pytest.raises(ValueError, match="between 1 and 500"):
        await ListAssetsNode().execute(ctx)


async def test_list_assets_rejects_oversize_limit() -> None:
    # R6: an unbounded limit must not reach the SQL `LIMIT` (API clamps le=500).
    ctx = FakeExecutionContext(params={"limit": 10_000_000})
    with pytest.raises(ValueError, match="between 1 and 500"):
        await ListAssetsNode().execute(ctx)


async def test_list_assets_rejects_unknown_kind() -> None:
    # R6: an unknown kind must error, not silently return empty results.
    ctx = FakeExecutionContext(params={"kind": "spaceship"})
    with pytest.raises(ValueError, match="unknown type"):
        await ListAssetsNode().execute(ctx)


# -- Contract conformance (§17.2/§17.3 Node) ----------------------------------


class TestSaveAssetNodeContract(NodeContract):
    def make_node(self) -> SaveAssetNode:
        return SaveAssetNode()


class TestLoadAssetNodeContract(NodeContract):
    def make_node(self) -> LoadAssetNode:
        return LoadAssetNode()

    def make_context(self) -> FakeExecutionContext:
        ctx = FakeExecutionContext(params={"asset_id": "asset_0"})
        _seed_asset(ctx.assets, name="logo", kind="image", data=b"png", mime="image/png")
        return ctx


class TestListAssetsNodeContract(NodeContract):
    def make_node(self) -> ListAssetsNode:
        return ListAssetsNode()
