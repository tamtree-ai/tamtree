"""P14 T7 (§17.6, CONTRACTS_VERSION 1.3.0): the bidirectional `BinaryStore`
handle — put-then-get round trip, and its `is-a BinaryPutter` relationship."""

from tamtree_plugin_sdk import BinaryPutter, BinaryStore
from tamtree_plugin_sdk.testing.fakes import FakeBinaryPutter, FakeBinaryStore


def test_binary_store_is_a_binary_putter() -> None:
    """A `BinaryStore` satisfies `BinaryPutter` (so anywhere the T6 put-only
    handle is accepted, a bidirectional store also fits); the reverse is not
    true — the crew handle stays put-only."""
    store = FakeBinaryStore(workspace_id="ws_a", binaries={})
    assert isinstance(store, BinaryStore)
    assert isinstance(store, BinaryPutter)
    putter = FakeBinaryPutter(workspace_id="ws_a", binaries={})
    assert isinstance(putter, BinaryPutter)
    assert not isinstance(putter, BinaryStore)


async def test_get_binary_reads_back_what_put_binary_wrote() -> None:
    store = FakeBinaryStore(workspace_id="ws_a", binaries={})
    ref = await store.put_binary(b"hello media", "video/mp4", "out.mp4")
    assert await store.get_binary(ref) == b"hello media"
    assert ref.mime_type == "video/mp4"
    assert ref.storage_key.startswith("ws/ws_a/binary/")
