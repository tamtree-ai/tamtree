"""An MCP server exposing `lookup_order` over stdio (the Path A external tool).

Run it with the `orders-mcp` console script, then register it in a Tamtree
workspace and bind it to the template's `requires.mcp` slot `orders` (§17.9 v2).
The crew calls `lookup_order` through that binding.
"""

from mcp.server.fastmcp import FastMCP

from orders_mcp.tools import lookup_order

mcp = FastMCP("orders-mcp")


@mcp.tool()
def lookup_order_tool(order_id: str) -> dict[str, object]:
    """Look up an order's status, item, and ETA by its order id (e.g. 'A-1001')."""
    order = lookup_order(order_id)
    return {
        "order_id": order.order_id,
        "status": order.status,
        "item": order.item,
        "eta": order.eta,
        "found": order.found,
    }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
