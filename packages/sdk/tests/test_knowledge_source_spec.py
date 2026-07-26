"""§17.10 `KnowledgeSource` — a knowledge source authored as YAML (G5)."""

import json
from typing import Any

import pytest
import yaml
from pydantic import ValidationError
from tamtree_sdk import KnowledgeSourceSpec, ResourceEnvelope
from tamtree_sdk.resources import ResourceKind

_YAML = """
apiVersion: tamtree.dev/v1
kind: KnowledgeSource
metadata:
  name: acme-tickets
spec:
  kind: acme-tickets
  display_name: Acme Tickets
  description: Support tickets from the Acme REST API
  params:
    - {name: project, label: Project key, type: string, required: true}
  credentials:
    - {type: api_key, required: true}
  operation:
    url: https://api.acme.example/v2/projects/{param.project}/tickets
    auth: {kind: bearer, credential_field: api_key}
    pagination: {mode: cursor, cursor_path: next, cursor_param: after}
    response: {format: json, record_path: data.items}
  records:
    id_key: id
    embed_keys: [subject, body]
    metadata_keys: [status, priority, created_at]
"""


def _spec(**overrides: Any) -> KnowledgeSourceSpec:
    base: dict[str, Any] = {
        "kind": "acme-tickets",
        "display_name": "Acme Tickets",
        "params": [{"name": "project", "label": "Project", "type": "string", "required": True}],
        "credentials": [{"type": "api_key"}],
        "operation": {
            "url": "https://api.acme.example/v2/projects/{param.project}/tickets",
            "auth": {"kind": "bearer", "credential_field": "api_key"},
            "response": {"record_path": "data.items"},
        },
        "records": {"id_key": "id", "embed_keys": ["subject", "body"]},
    }
    base.update(overrides)
    return KnowledgeSourceSpec.model_validate(base)


def test_the_kind_is_a_resource_kind() -> None:
    from typing import get_args

    assert "KnowledgeSource" in get_args(ResourceKind)


def test_the_worked_yaml_parses_as_a_resource() -> None:
    envelope = ResourceEnvelope.model_validate(yaml.safe_load(_YAML))
    assert envelope.kind == "KnowledgeSource"
    spec = KnowledgeSourceSpec.model_validate(envelope.spec)
    assert spec.kind == "acme-tickets"
    assert spec.operation.pagination.mode == "cursor"
    assert spec.records.metadata_keys == ["status", "priority", "created_at"]


def test_it_round_trips() -> None:
    """It lives in YAML inside a template package, so this is load-bearing."""
    spec = _spec()
    assert KnowledgeSourceSpec.model_validate(json.loads(spec.model_dump_json())) == spec


def test_unknown_spec_keys_are_refused() -> None:
    with pytest.raises(ValidationError):
        _spec(retries=3)


# -- the manifest it materializes ----------------------------------------------


def test_it_materializes_an_extension_manifest() -> None:
    manifest = _spec().extension_manifest()
    assert manifest.name == "acme-tickets"
    assert manifest.display_name == "Acme Tickets"
    assert [param.name for param in manifest.params] == ["project"]
    assert [cred.type for cred in manifest.credentials] == ["api_key"]


def test_the_tier_is_forced_not_read() -> None:
    """A resource is data installed at runtime; it cannot claim to be code."""
    assert _spec().extension_manifest().tier == "declarative"


# -- versions (D-H1) -----------------------------------------------------------


def test_a_spec_defaults_to_version_one() -> None:
    assert _spec().version == 1


def test_version_zero_and_below_are_refused() -> None:
    """Versions order; a zero or a negative makes "did it go up?" unanswerable."""
    with pytest.raises(ValidationError):
        _spec(version=0)
    with pytest.raises(ValidationError):
        _spec(version=-1)


def test_the_materialized_manifest_carries_the_specs_version() -> None:
    """The inventory and the config form read the manifest, never the spec — so
    a version that stopped here would be invisible to every consumer of it."""
    assert _spec(version=3).extension_manifest().version == 3


# -- validation that catches an author's mistake at install, not at fetch ------


def test_a_param_placeholder_must_name_a_declared_param() -> None:
    with pytest.raises(ValidationError, match="not a declared param"):
        _spec(
            params=[],
            operation={"url": "https://api.acme.example/{param.project}"},
            credentials=[],
        )


def test_a_credential_placeholder_needs_a_declared_credential() -> None:
    with pytest.raises(ValidationError, match="declares no credential"):
        _spec(
            credentials=[],
            operation={
                "url": "https://api.acme.example/x",
                "headers": {"X-Key": "{credential.api_key}"},
            },
        )


def test_the_operations_own_security_rules_still_apply() -> None:
    """The embedded spec is validated as an `HttpOperationSpec` first."""
    with pytest.raises(ValidationError, match="scheme or host"):
        _spec(operation={"url": "https://{credential.api_key}.evil.example/x"})


# -- the record mapping --------------------------------------------------------


def test_embed_keys_are_required() -> None:
    with pytest.raises(ValidationError):
        _spec(records={"id_key": "id", "embed_keys": []})


def test_a_key_cannot_be_both_indexed_text_and_metadata() -> None:
    """Duplicating it silently doubles its weight in the embedding."""
    with pytest.raises(ValidationError, match="both embed_keys and metadata_keys"):
        _spec(records={"id_key": "id", "embed_keys": ["subject"], "metadata_keys": ["subject"]})


def test_duplicate_embed_keys_are_refused() -> None:
    with pytest.raises(ValidationError, match="duplicates"):
        _spec(records={"id_key": "id", "embed_keys": ["subject", "subject"]})
