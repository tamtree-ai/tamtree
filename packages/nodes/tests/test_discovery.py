"""P1.7: tamtree-nodes registers through real entry points like any other
plugin (D10) — discovery finds every utility node and the tool runtime."""

from tamtree_sdk import PluginRegistry

EXPECTED_NODES = {
    "tamtree.manual_trigger",
    "tamtree.noop",
    "tamtree.set",
    "tamtree.if",
    "tamtree.switch",
    "tamtree.merge",
    "tamtree.filter",
    "tamtree.wait",
    "tamtree.code",
    "tamtree.http_request",
}


def test_entry_point_discovery_registers_nodes_and_tool_runtime() -> None:
    registry = PluginRegistry()
    registry.discover()
    assert set(registry.nodes()) >= EXPECTED_NODES
    assert "subprocess" in registry.tools()
    plugin = registry.plugins()["tamtree-nodes"]
    assert "node" in plugin.manifest.kinds
    assert "tool" in plugin.manifest.kinds
