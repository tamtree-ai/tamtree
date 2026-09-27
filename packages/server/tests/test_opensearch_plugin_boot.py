"""The OpenSearch adapter is discovered through its entry point like any plugin.

A family entry point, not a `tamtree.plugins` callable: this adapter is
configured per connection, so there is no boot-time condition to check and
nothing for a `register()` to decide. Whether the kernel accepts it is the
kernel's question, so the test lives here; the plugin's own tests import only
`tamtree_plugin_sdk` (D17 P3, T3.5). Moved from
`plugins/tamtree-vectorstore-opensearch/tests/test_opensearch_plugin.py`.
"""

from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.groups import GROUP_VECTOR_STORES

# By name, as `test_qdrant_plugin_boot.py` does: nothing in `packages/server`
# imports a plugin (Rule 7), so the adapter arrives only through its entry point.
PLUGIN_NAME = "tamtree-vectorstore-opensearch"


def test_the_entry_point_registers_the_adapter_under_opensearch() -> None:
    registry = PluginRegistry()
    registry.discover()
    adapter = registry.vector_stores()["opensearch"]
    assert type(adapter).__name__ == "OpenSearchAdapter"
    assert type(adapter).__module__.split(".")[0] == "tamtree_vectorstore_opensearch"
    assert registry.provider_plugin(GROUP_VECTOR_STORES, "opensearch") == PLUGIN_NAME
