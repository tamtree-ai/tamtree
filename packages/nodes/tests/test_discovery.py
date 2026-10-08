"""P1.7: tamtree-nodes registers through real entry points like any other
plugin (D10) — discovery finds every utility node and the tool runtime."""

from tamtree_kernel import PluginRegistry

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
    "tamtree.slack_post_message",
    "tamtree.github_create_issue",
    "tamtree.telegram_send_message",
    "tamtree.notion_create_page",
    "tamtree.google_sheets_append",
    "tamtree.gmail_send",
    "tamtree.s3_put_object",
    "tamtree.postgres_query",
    "tamtree.save_asset",
    "tamtree.load_asset",
    "tamtree.list_assets",
    "tamtree.digest_trigger",
    "tamtree.digest_add",
}


def test_entry_point_discovery_registers_nodes_and_tool_runtime() -> None:
    registry = PluginRegistry()
    registry.discover()
    assert set(registry.nodes()) >= EXPECTED_NODES
    assert "subprocess" in registry.tools()
    assert "git" in registry.skill_sources()  # P9.6 — the first SkillSource
    plugin = registry.plugins()["tamtree-nodes"]
    assert "node" in plugin.manifest.kinds
    assert "tool" in plugin.manifest.kinds
    assert "skill_source" in plugin.manifest.kinds
