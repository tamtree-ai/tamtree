"""Tamtree as an MCP server at `/v1/mcp` — moved to the `tamtree_server.mcp`
package (Tamtree MCP M3.1). This module keeps the import path `v1.py`, `app.py`
and existing callers use."""

from tamtree_server.mcp.server import MCP_TOOL_SCOPE, mcp_http_endpoint, mcp_lifespan

__all__ = ["MCP_TOOL_SCOPE", "mcp_http_endpoint", "mcp_lifespan"]
