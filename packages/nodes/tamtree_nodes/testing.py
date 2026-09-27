"""Test helper for node authors — re-exports the P5.4 ``NodeTestKit`` surface."""

from tamtree_plugin_sdk.testing import FakeContext, NodeTestKit

# Back-compat alias: existing tests import ``NodeTestContext``.
NodeTestContext = FakeContext

__all__ = ["FakeContext", "NodeTestContext", "NodeTestKit"]
