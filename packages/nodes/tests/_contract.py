"""Hold a node to its own declaration (§17.12).

A `PortSpec.output_schema` is a promise a stock node makes to every flow that
uses it: these are the fields you can map before you have run anything. Nothing
enforces it at run time — a contract is descriptive by design — so the only
thing standing between a declaration and a quiet lie is a test.

This is that test, and it is the drift check the product shows authors, pointed
at ourselves: run the node, infer the shape of what came out, and refuse any
difference. A node whose emitter grows a field, renames one, or stops sending a
required one fails here, in the same commit that changed it, rather than as a
badge on someone's canvas three releases later.
"""

from typing import Any

from tamtree_kernel.contract import detect_drift, infer_schema_from_items
from tamtree_plugin_sdk import Item


def assert_matches_declaration(
    node: Any,
    outputs: dict[str, list[Item]],
    *,
    port: str = "main",
) -> None:
    """Refuse any drift between a node's declared port shape and what it just
    produced. A node that declares nothing is skipped, not failed — declaring
    is optional and always will be."""
    spec = next((p for p in node.manifest.outputs if p.name == port), None)
    assert spec is not None, f"{node.manifest.name} has no {port!r} output port"
    if not spec.output_schema:
        return
    items = [item.model_dump(mode="json", by_alias=True) for item in outputs.get(port, [])]
    assert items, (
        f"{node.manifest.name} produced nothing on {port!r} to check the declaration against"
    )
    drift = detect_drift(spec.output_schema, infer_schema_from_items(items))
    assert not drift, "\n".join(
        [
            f"{node.manifest.name} does not emit what it declares:",
            *(entry.detail for entry in drift),
        ]
    )
