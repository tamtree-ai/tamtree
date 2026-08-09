"""tamtree-nodes-delivery-preprocess — deterministic delivery-log preprocessor.

`logic` is importable without the Tamtree SDK (unit tests). `NODES` / the node
class load only when the SDK is present (plugin boot).
"""

from __future__ import annotations

from typing import Any

from tamtree_nodes_delivery_preprocess.logic import preprocess_shipment

__all__ = ["NODES", "DeliveryPreprocessNode", "preprocess_shipment"]


def __getattr__(name: str) -> Any:
    if name in {"NODES", "DeliveryPreprocessNode"}:
        from tamtree_nodes_delivery_preprocess.node import DeliveryPreprocessNode

        if name == "DeliveryPreprocessNode":
            return DeliveryPreprocessNode
        return [DeliveryPreprocessNode]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
