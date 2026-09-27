"""The shipped `minio-docs-to-knowledge` worked example actually works.

`examples/packages/minio-docs-to-knowledge/` is the answer to "process a list
one item at a time and tell me how it went": list a MinIO prefix, hand each
object to a sub-workflow, and roll the passes up into one line. It is a file a
third party reads and copies, so these tests read the **shipped YAML**, never a
copy, and put it through the checks the product would apply at install:

- both flows validate against the **real registered node manifests**, so a param
  the palette does not have, or a graph rule the engine enforces, fails here
  rather than at install;
- every `{{ }}` expression resolves through the **real evaluator** against
  representative items, so a wrong subscript path is caught here rather than
  after a summarising model call per document.

The mechanics the example depends on — the loop's `status` port, `Return`, and
`on_item_error: skip` — are covered in `packages/engine/tests/test_loop.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from tamtree_engine.expressions.evaluator import ExpressionScope
from tamtree_engine.expressions.interpolate import resolve
from tamtree_engine.graph import validate_flow
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import Item

# The example is built on the MinIO connector, which is a plugin — a workspace
# member so the repo's gates cover it, but deliberately NOT in the default
# install. `uv run` re-syncs to that default set and removes it, so without this
# guard the file passes on a machine that happens to have it and fails on CI.
# Skipping is right rather than installing it here: the point of `plugins/*`
# being optional is that the product works without them, and a test that forced
# one present would quietly assert the opposite.
pytest.importorskip(
    "tamtree_connector_minio",
    reason="the MinIO connector is an optional plugin; install it to cover this example",
)

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKAGE = REPO_ROOT / "examples" / "packages" / "minio-docs-to-knowledge" / "template"
FLOWS = PACKAGE / "flows"

FLOW_NAMES = ("minio-docs-to-knowledge", "index-one-document")


def _definition(name: str) -> FlowDefinition:
    document = yaml.safe_load((FLOWS / f"{name}.yaml").read_text())
    return FlowDefinition.model_validate(document["spec"])


def _manifests() -> dict[str, Any]:
    registry = PluginRegistry()
    registry.discover()
    return {node_name: impl.manifest for node_name, impl in registry.nodes().items()}


#: What each step actually sees. `listed` is one `minio.list_objects` item;
#: `read` is what `minio.read_object` emits; `chunk` is a `knowledge_chunk`
#: piece; `indexed` is the upsert's reply.
LISTED = {"bucket": "docs", "key": "handbook/policies.md", "size_bytes": 72}
READ = {"bucket": "docs", "key": "handbook/policies.md", "text": "Expenses are reimbursed."}
SUMMARY = {"text": "A short policy note about expenses."}
CHUNK = {"text": "Expenses are reimbursed.", "is_chunk": True}
INDEXED = {"document_id": "doc-1", "chunk_count": 3, "text": "Expenses are reimbursed."}
STATUS = {"status": "succeeded", "count": 5, "iteration": 0}


@pytest.mark.parametrize("name", FLOW_NAMES)
def test_the_flow_validates_against_the_real_node_manifests(name: str) -> None:
    validate_flow(_definition(name), _manifests())


@pytest.mark.parametrize("name", FLOW_NAMES)
def test_every_node_type_is_one_the_product_actually_registers(name: str) -> None:
    manifests = _manifests()
    for node in _definition(name).nodes:
        assert node.type in manifests, f"{name}: {node.type!r} is not a registered node"


def test_the_body_declares_its_input_contract_and_ends_in_a_return() -> None:
    """The two things that make this a *body* rather than a flow that happens to
    be pointed at. Without the trigger it cannot be called at all; without the
    Return the caller reads back whichever step sorted last, which here would be
    the index step's raw reply rather than an account of the document."""
    body = _definition("index-one-document")
    assert body.nodes[0].type == "tamtree.subworkflow_trigger"
    schema = body.nodes[0].params["input_schema"]
    assert schema["required"] == ["bucket", "key"]
    assert body.nodes[-1].type == "tamtree.return"
    assert body.nodes_in_order[-1] == body.nodes[-1].id


def test_the_parent_loops_one_document_per_pass_and_tolerates_a_bad_one() -> None:
    parent = _definition("minio-docs-to-knowledge")
    loop = next(node for node in parent.nodes if node.type == "tamtree.loop")
    assert loop.params["flow_id"] == "index-one-document"
    assert loop.params["batch_size"] == 1  # a pass IS one document
    assert loop.params["on_item_error"] == "skip"  # one bad PDF is not the run
    # A prefix bigger than this is refused before pass 0 rather than truncated.
    assert loop.params["max_iterations"] == 500


def test_the_rollup_reads_status_and_not_main() -> None:
    """The point of the whole example. `main` holds the bodies' output items with
    nothing tying one back to its document, and a pass that indexed nothing does
    not appear on it at all — so a tally built on `main` would silently undercount."""
    parent = _definition("minio-docs-to-knowledge")
    loop = next(node for node in parent.nodes if node.type == "tamtree.loop")
    out = [c for c in parent.connections if c.from_node == loop.id]
    assert [c.from_port for c in out] == ["status"]


def _resolve(value: Any, item: dict[str, Any]) -> Any:
    return resolve(value, ExpressionScope(item=Item.model_validate({"json": item})))


def test_body_expressions_resolve_against_representative_items() -> None:
    body = {node.id: node for node in _definition("index-one-document").nodes}

    assert _resolve(body["read"].params["bucket"], LISTED) == "docs"
    assert _resolve(body["read"].params["key"], LISTED) == "handbook/policies.md"
    # Everything after `summarize` reaches back with $node(...), because Chat
    # replaces the item json with its own reply — the trap this example exists
    # partly to demonstrate. Those cannot resolve without a run, so this asserts
    # the *form* rather than the value.
    for expr in (
        body["summarize"].params["prompt"],
        body["split"].params["text"],
        body["index"].params["doc_key"],
    ):
        assert "$node(" in expr and "']" in expr, expr
    assert _resolve(body["index"].params["text"], CHUNK) == "Expenses are reimbursed."
    assert _resolve(body["done"].params["data"]["chunks"], INDEXED) == 3


def test_parent_expressions_resolve_against_the_status_port() -> None:
    parent = {node.id: node for node in _definition("minio-docs-to-knowledge").nodes}
    report = parent["report"].params["fields"]
    assert _resolve(report["outcome"], STATUS) == "succeeded"
    assert _resolve(report["documents"], STATUS) == 5


def test_the_package_declares_the_credential_slot_and_the_minio_plugin() -> None:
    """A package may not ship a credential, and a flow whose slot is unbound is
    refused at install — so the slot has to be declared here and bound by name
    on the nodes, which is what makes the package portable."""
    spec = yaml.safe_load((PACKAGE / "template.yaml").read_text())["spec"]
    assert spec["requires"]["credentials"] == [{"type": "minio", "slot": "minio"}]
    assert "tamtree-connector-minio" in [p["name"] for p in spec["requires"]["plugins"]]
    for name in FLOW_NAMES:
        for node in _definition(name).nodes:
            if node.type.startswith("minio."):
                assert node.credentials == {"minio": "minio"}, node.id
