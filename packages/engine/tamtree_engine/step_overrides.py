"""flow-test-management R2: a test case's step setting overrides.

A case can run the flow under another configuration — a different model,
prompt or threshold on chosen steps — without editing the flow. The overrides
ride the run's options doc (`RunOptions.overrides`) and are laid over the
definition each time the run loads it.
"""

from collections.abc import Mapping
from typing import Any

from tamtree_kernel.flowdef import FlowDefinition

__all__ = ["apply_step_overrides"]


def apply_step_overrides(
    definition: FlowDefinition, overrides: Mapping[str, Mapping[str, Any]]
) -> FlowDefinition:
    """The definition with each named step's params replaced key by key.

    A step the flow no longer has is skipped: the case reads as stale (its
    fixture names it) rather than failing here. The result is validated as a
    whole, so an override can't produce a definition the flow couldn't have."""
    known = {node.id for node in definition.nodes}
    applicable = {
        step: dict(params) for step, params in overrides.items() if step in known and params
    }
    if not applicable:
        return definition
    data = definition.model_dump(mode="json", by_alias=True)
    for node in data["nodes"]:
        params = applicable.get(node["id"])
        if params:
            node["params"] = {**(node.get("params") or {}), **params}
    return FlowDefinition.model_validate(data)
