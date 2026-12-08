"""The orders lookup tool — an ordinary typed function over fixture data.

Pure and unit-testable: `server.py` is only a thin MCP adapter over this, so the
crew's `lookup_order` binding exercises real code without a database. A real tool
would query an orders service; the fixtures keep the example hermetic.
"""

from dataclasses import dataclass

_ORDERS: dict[str, dict[str, str]] = {
    "A-1001": {"status": "shipped", "item": "Standing desk", "eta": "2026-07-28"},
    "A-1002": {"status": "processing", "item": "Ergo chair", "eta": "2026-08-02"},
    "A-1003": {"status": "delivered", "item": "Monitor arm", "eta": "2026-07-20"},
}


@dataclass
class Order:
    order_id: str
    status: str
    item: str
    eta: str
    found: bool


def lookup_order(order_id: str) -> Order:
    """Look up an order by id. Unknown ids return `found=False` rather than
    raising, so the crew can answer gracefully."""
    record = _ORDERS.get(order_id.strip().upper())
    if record is None:
        return Order(order_id=order_id, status="unknown", item="", eta="", found=False)
    return Order(order_id=order_id, found=True, **record)
