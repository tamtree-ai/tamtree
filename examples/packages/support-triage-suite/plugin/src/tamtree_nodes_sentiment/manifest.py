"""The §17.8 manifest for the sentiment node — its palette identity, ports, and
typed params. Kept in its own module so `node.py` and the entry point share one
source of truth (and `nodes.sentiment(...)` in the authoring SDK reads it)."""

from tamtree_plugin_sdk import NodeManifest

MANIFEST = NodeManifest.model_validate(
    {
        "name": "support.sentiment",
        "display_name": "Sentiment",
        "description": "Classify each item's text as positive / neutral / negative (heuristic).",
        "category": "Support",
        "kind": "action",
        "version": 1,
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [
            {
                "name": "text_field",
                "label": "Text field",
                "type": "string",
                "default": "text",
                "description": "Which item field holds the text to classify.",
            }
        ],
    }
)
