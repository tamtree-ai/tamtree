"""Canvas node wrapping the pure preprocess helpers."""

from __future__ import annotations

from typing import Any, ClassVar

from tamtree_plugin_sdk import ExecutionContext, Item

from tamtree_nodes_delivery_preprocess.logic import preprocess_shipment
from tamtree_nodes_delivery_preprocess.manifest import MANIFEST


class DeliveryPreprocessNode:
    """Deduplicate / consolidate delivery rows and classify noise vs exception."""

    name: ClassVar[str] = MANIFEST.name
    manifest = MANIFEST

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        field = str(ctx.param("rows_field") or "rows")
        out: list[Item] = []
        for item in ctx.input_items():
            payload = dict(item.json_ or {})
            rows = payload.get(field)
            if rows is None:
                # Single-row trigger: the item itself is the log row.
                rows = [payload]
            if not isinstance(rows, list):
                rows = [rows]
            typed_rows: list[dict[str, Any]] = [
                dict(r) if isinstance(r, dict) else {"value": r} for r in rows
            ]
            result = preprocess_shipment(typed_rows)
            merged = {**payload, **result}
            out.append(Item.model_validate({"json": merged, "binary": item.binary}))
        return {"main": out}
