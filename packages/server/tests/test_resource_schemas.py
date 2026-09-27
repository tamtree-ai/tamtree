"""DP-B/B6 — the committed JSON Schemas for the §17.10 resource kinds are current,
self-consistent, and actually validate authored YAML (accept the good, reject the
broken). Pure: no database, no network.
"""

import importlib.util
import json
from pathlib import Path
from typing import Any, get_args

import pytest
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from tamtree_kernel import ResourceKind

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SCHEMAS_DIR = _REPO_ROOT / "schemas"
_GOLDEN_FLOW = (
    _REPO_ROOT / "packages" / "authoring" / "tests" / "data" / "github-issues-to-slack.yaml"
)


def _load_generator() -> Any:
    """Import `scripts/gen_schemas.py` (not a package) by file path."""
    path = _REPO_ROOT / "scripts" / "gen_schemas.py"
    spec = importlib.util.spec_from_file_location("gen_schemas", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_KINDS = list(get_args(ResourceKind))


def _schema(kind: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((_SCHEMAS_DIR / f"{kind}.schema.json").read_text())
    return data


@pytest.mark.parametrize("kind", _KINDS)
def test_every_kind_has_a_committed_schema(kind: str) -> None:
    assert (_SCHEMAS_DIR / f"{kind}.schema.json").is_file()


@pytest.mark.parametrize("kind", _KINDS)
def test_committed_schema_is_a_valid_draft_2020_12(kind: str) -> None:
    Draft202012Validator.check_schema(_schema(kind))


@pytest.mark.parametrize("kind", _KINDS)
def test_committed_schema_is_current(kind: str) -> None:
    """Pytest mirror of `make schemas-check`: regenerating from the SDK models
    must reproduce the committed file byte-for-byte (deterministic)."""
    gen = _load_generator()
    regenerated = json.dumps(gen.build_schema(kind), indent=2, sort_keys=True) + "\n"
    committed = (_SCHEMAS_DIR / f"{kind}.schema.json").read_text()
    assert regenerated == committed, f"schemas/{kind}.schema.json is stale — run `make schemas`"


def test_no_stale_schema_files() -> None:
    on_disk = {p.stem.removesuffix(".schema") for p in _SCHEMAS_DIR.glob("*.schema.json")}
    assert on_disk == set(_KINDS)


def test_golden_flow_yaml_validates_against_flow_schema() -> None:
    """A real compiled Flow envelope (the authoring golden) validates — the
    'examples/ YAML validates against the schemas' acceptance."""
    doc = yaml.safe_load(_GOLDEN_FLOW.read_text())
    Draft202012Validator(_schema("Flow")).validate(doc)


def test_valid_skill_envelope_validates() -> None:
    envelope = {
        "apiVersion": "tamtree.dev/v1",
        "kind": "Skill",
        "metadata": {"name": "triage-policy"},
        "spec": {"name": "triage-policy", "content_md": "# Triage policy\n"},
    }
    Draft202012Validator(_schema("Skill")).validate(envelope)


def test_broken_flow_kind_mismatch_is_rejected() -> None:
    doc = yaml.safe_load(_GOLDEN_FLOW.read_text())
    doc["kind"] = "Agent"  # spec is a Flow, kind says Agent
    with pytest.raises(ValidationError):
        Draft202012Validator(_schema("Flow")).validate(doc)


def test_broken_flow_missing_required_spec_field_is_rejected() -> None:
    doc = yaml.safe_load(_GOLDEN_FLOW.read_text())
    doc["spec"].pop("nodes_in_order")  # FlowDefinition requires it
    with pytest.raises(ValidationError):
        Draft202012Validator(_schema("Flow")).validate(doc)


def test_unknown_top_level_key_is_rejected() -> None:
    doc = yaml.safe_load(_GOLDEN_FLOW.read_text())
    doc["surprise"] = True  # envelope forbids extra keys
    with pytest.raises(ValidationError):
        Draft202012Validator(_schema("Flow")).validate(doc)
