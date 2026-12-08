from orders_mcp.tools import lookup_order


def test_known_order() -> None:
    order = lookup_order("A-1001")
    assert order.found
    assert order.status == "shipped"
    assert order.item == "Standing desk"


def test_case_and_whitespace_insensitive() -> None:
    assert lookup_order("  a-1002 ").found


def test_unknown_order_is_graceful() -> None:
    order = lookup_order("Z-9999")
    assert not order.found
    assert order.status == "unknown"
