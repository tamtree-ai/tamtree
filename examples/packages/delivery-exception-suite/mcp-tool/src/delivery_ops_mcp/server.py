"""MCP server exposing delivery-ops fixture tools over stdio."""

from mcp.server.fastmcp import FastMCP

from delivery_ops_mcp import tools

mcp = FastMCP("delivery-ops-mcp")


@mcp.tool()
def read_delivery_logs_tool() -> list[dict]:
    """Read all delivery log rows from the fixture CSV (noisy multi-row events)."""
    return tools.read_delivery_logs()


@mcp.tool()
def shipment_rows_tool(shipment_id: str) -> list[dict]:
    """Return every delivery-log row for a shipment id (e.g. SHP-002)."""
    return tools.shipment_rows(shipment_id)


@mcp.tool()
def lookup_customer_profile_tool(customer_id: str, include_pii: bool = False) -> dict:
    """Fetch a customer profile. Pass include_pii=true only when drafting customer messages."""
    return tools.lookup_customer_profile(customer_id, include_pii=include_pii)


@mcp.tool()
def check_locker_availability_tool(zip_code: str, package_size: str) -> list[dict]:
    """Find lockers in a zip code and mark size/capacity eligibility."""
    return tools.check_locker_availability(zip_code, package_size)


@mcp.tool()
def check_escalation_rules_tool(
    customer_tier: str,
    exceptions_last_90d: int,
    attempt_number: int,
    package_type: str,
    status_code: str,
    status_description: str,
) -> dict:
    """Run the deterministic escalation rule engine (automatic + discretionary triggers)."""
    return tools.check_escalation_rules(
        customer_tier=customer_tier,
        exceptions_last_90d=exceptions_last_90d,
        attempt_number=attempt_number,
        package_type=package_type,
        status_code=status_code,
        status_description=status_description,
    )


@mcp.tool()
def search_playbook_tool(query: str) -> list[dict]:
    """Search the exception-resolution playbook; returns chunks with page numbers."""
    return tools.search_playbook(query)


def main() -> None:
    import os

    # Tamtree studio sync uses streamable-http (not SSE). Override with
    # TAMTREE_MCP_TRANSPORT=stdio for local CLI, or sse for legacy clients.
    transport = os.environ.get("TAMTREE_MCP_TRANSPORT", "streamable-http")
    if transport == "stdio":
        mcp.run(transport="stdio")
        return
    # host/port for SSE / streamable-http
    host = os.environ.get("FASTMCP_HOST", "127.0.0.1")
    port = int(os.environ.get("FASTMCP_PORT", "8765"))
    mcp.settings.host = host
    mcp.settings.port = port
    mcp.run(transport=transport)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
