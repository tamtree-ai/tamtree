"""Palette identity for the delivery preprocess node."""

from tamtree_plugin_sdk import NodeManifest

MANIFEST = NodeManifest.model_validate(
    {
        "name": "delivery.preprocess",
        "display_name": "Delivery preprocess",
        "description": (
            "Deduplicate delivery-log rows, consolidate a shipment event, "
            "flag routine noise, and scan free-text for prompt injection."
        ),
        "category": "Logistics",
        "kind": "action",
        "version": 1,
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [
            {
                "name": "rows_field",
                "label": "Rows field",
                "type": "string",
                "default": "rows",
                "description": (
                    "Item field holding a list of delivery-log row dicts for one shipment. "
                    "If empty, the whole item json is treated as a single row."
                ),
            }
        ],
    }
)
