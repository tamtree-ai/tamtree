"""Every MCP tool module. Importing this package registers them all."""

from tamtree_server.mcp.tools import catalog, flows, runs, workspace

__all__ = ["catalog", "flows", "runs", "workspace"]
