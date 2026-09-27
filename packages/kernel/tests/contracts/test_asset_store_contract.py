"""The in-memory `FakeAssetStore` through the §17.3 `AssetStore` contract base."""

from tamtree_kernel.testing import AssetStoreContract
from tamtree_plugin_sdk.testing.fakes import FakeAssetStore


class TestFakeAssetStoreContract(AssetStoreContract):
    def make_store(self) -> FakeAssetStore:
        return FakeAssetStore(workspace_id="ws_test", run_id="run_test", binaries={})
