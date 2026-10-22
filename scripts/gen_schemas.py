#!/usr/bin/env python3
"""Generate JSON Schema for every §17.10 resource kind into `schemas/` (DP-B/B6).

Deterministic + committed: `make schemas` followed by `git diff --exit-code
schemas/` is a CI gate (see `.github/workflows/ci.yml`), the same discipline as
the generated clients (A4). Each file describes the `apiVersion/kind/metadata/spec`
envelope for one kind. Where the SDK has a canonical spec model (Flow →
`FlowDefinition`, Skill → `SkillDocument`) the `spec` is fully described from that
model; the other kinds serialize ad-hoc config dicts (§17.10), so their `spec` is
an open object.

The schema is the *authored YAML* contract, so it is generated straight from the
same SDK models the server validates against — never a hand-maintained parallel.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

from pydantic import BaseModel, TypeAdapter
from tamtree_evals import AnyAssertion, FlowFixture
from tamtree_kernel import (
    RESOURCE_API_VERSION,
    AgentSpec,
    AssetSpec,
    DeclarativeNodeSpec,
    EvalSuiteSpec,
    FlowDefinition,
    KnowledgeBaseSpec,
    KnowledgeSourceSpec,
    PersonaSpec,
    PolicySpec,
    ResourceKind,
    ResourceMeta,
)
from tamtree_plugin_sdk import SkillDocument

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"

# Kinds whose `spec` has a canonical pydantic model; the rest get an open object.
# Agent/Persona/Policy/KnowledgeBase used to be in "the rest" — their published
# schema was a bare `{"type": "object"}`, which described nothing and caught
# nothing (P3: it is why schema-validating a package against these files would
# have been a no-op for exactly the kinds that needed it). They now generate
# from `tamtree_kernel.resources`' canonical models, the same ones the package
# parser enforces.
#
# `Skill` stays on `SkillDocument` deliberately: that is the Git-sync document
# shape, and this file is the authored-YAML contract for both consumers. The
# package parser uses the narrower `SkillSpec`, a subset of it.
_SPEC_MODELS: dict[str, type[BaseModel]] = {
    "Flow": FlowDefinition,
    "Skill": SkillDocument,
    "KnowledgeSource": KnowledgeSourceSpec,
    "Node": DeclarativeNodeSpec,
    "Agent": AgentSpec,
    "Persona": PersonaSpec,
    "Policy": PolicySpec,
    "KnowledgeBase": KnowledgeBaseSpec,
    "EvalSuite": EvalSuiteSpec,
    "Asset": AssetSpec,
}


def _hoist_defs(schema: dict[str, Any], root_defs: dict[str, Any]) -> dict[str, Any]:
    """Move a nested model schema's `$defs` up to the document root so its
    root-relative `#/$defs/...` refs still resolve once it is embedded under a
    property. Returns the schema without its own `$defs`."""
    nested = schema.pop("$defs", None)
    if nested:
        root_defs.update(nested)
    return schema


def _merge_defs(root_defs: dict[str, Any], nested: dict[str, Any]) -> None:
    """Add a schema's `$defs` to the root, refusing a name two models define
    differently (one would silently describe the other)."""
    for name, definition in nested.items():
        if name in root_defs and root_defs[name] != definition:
            raise SystemExit(f"two models both define $defs/{name}")
        root_defs[name] = definition


def _type_eval_cases(root_defs: dict[str, Any]) -> None:
    """flow-test-management E1: an `EvalSuite` case's `fixture` and
    `assertions`, described. The kernel keeps both open (it sits below
    `tamtree_evals`, which owns their shape); the authored-YAML contract
    should not, or a hand-written case is checked only when it is imported."""
    fixture = FlowFixture.model_json_schema()
    _merge_defs(root_defs, fixture.pop("$defs", {}))
    # A model validator's rule, which pydantic can't put in the schema: a
    # whole-flow case says what its trigger emits (its items may be empty).
    fixture["required"] = ["trigger"]
    root_defs["FlowFixture"] = fixture
    assertion = TypeAdapter(AnyAssertion).json_schema()
    _merge_defs(root_defs, assertion.pop("$defs", {}))
    case = root_defs["EvalCaseSpec"]["properties"]
    case["fixture"]["anyOf"] = [{"$ref": "#/$defs/FlowFixture"}, {"type": "null"}]
    case["assertions"]["items"] = assertion


def build_schema(kind: str) -> dict[str, Any]:
    root_defs: dict[str, Any] = {}
    metadata = _hoist_defs(ResourceMeta.model_json_schema(), root_defs)
    spec_model = _SPEC_MODELS.get(kind)
    if spec_model is None:
        spec: dict[str, Any] = {
            "type": "object",
            "description": f"{kind} spec — open config (§17.10)",
        }
    else:
        spec = _hoist_defs(spec_model.model_json_schema(), root_defs)
    if kind == "EvalSuite":
        _type_eval_cases(root_defs)

    schema: dict[str, Any] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://tamtree.dev/schemas/{kind}.schema.json",
        "title": f"Tamtree {kind} resource (§17.10)",
        "type": "object",
        "additionalProperties": False,
        "required": ["apiVersion", "kind", "metadata"],
        "properties": {
            "apiVersion": {"const": RESOURCE_API_VERSION},
            "kind": {"const": kind},
            "metadata": metadata,
            "spec": spec,
        },
    }
    if root_defs:
        schema["$defs"] = root_defs
    return schema


def main() -> int:
    SCHEMAS_DIR.mkdir(exist_ok=True)
    kinds = list(get_args(ResourceKind))
    written: set[str] = set()
    for kind in kinds:
        name = f"{kind}.schema.json"
        (SCHEMAS_DIR / name).write_text(
            json.dumps(build_schema(kind), indent=2, sort_keys=True) + "\n"
        )
        written.add(name)
    # Prune schemas for kinds that no longer exist (append-only means this is rare,
    # but a rename must not leave a stale file behind).
    for existing in SCHEMAS_DIR.glob("*.schema.json"):
        if existing.name not in written:
            existing.unlink()
    print(f"wrote {len(written)} schema(s) to {SCHEMAS_DIR}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
