"""Tamtree code-first authoring SDK (DP-B).

Author flows and crews in typed Python, then `.compile()` to the canonical
§17.10 `FlowDefinition` — the same artifact the editor saves, validated by the
same single validation function (`tamtree_engine.graph.validate_flow`), never a
parallel format or a runtime.

This package is developer-time only: no Tamtree service imports it (enforced by
import-linter), so it may depend on the engine without touching the microkernel's
sdk-purity contract.
"""

from tamtree_authoring.builders import (
    Agent,
    AuthoringError,
    Crew,
    Member,
    NodeRef,
    NodeSpec,
    Pipeline,
    PortRef,
    node,
)
from tamtree_authoring.compiler import compile_flow, to_flow_resource, to_yaml
from tamtree_authoring.nodes import NodeFactory, NodeNamespace, nodes
from tamtree_authoring.project import (
    BuildTarget,
    ProjectConfig,
    ProjectError,
    compile_project,
    load_project_config,
    write_dist,
)

__all__ = [
    "Agent",
    "AuthoringError",
    "BuildTarget",
    "Crew",
    "Member",
    "NodeFactory",
    "NodeNamespace",
    "NodeRef",
    "NodeSpec",
    "Pipeline",
    "PortRef",
    "ProjectConfig",
    "ProjectError",
    "compile_flow",
    "compile_project",
    "load_project_config",
    "node",
    "nodes",
    "to_flow_resource",
    "to_yaml",
    "write_dist",
]
