"""H6/D-H5 — the `Node` resource: its fences, and the `{item.*}` namespace.

Every test here is a thing the model *could* express and deliberately refuses.
The fences are the task's scope statement made executable — a later change that
quietly widens one fails here rather than in a review nobody ran.
"""

from typing import Any, get_args

import pytest
from pydantic import ValidationError
from tamtree_kernel.declarative_node_spec import NODE_TYPE_PREFIX, DeclarativeNodeSpec
from tamtree_kernel.declarative_spec import DeclarativeExtensionSpec
from tamtree_kernel.knowledge_source_spec import KnowledgeSourceSpec
from tamtree_kernel.resources import ResourceEnvelope, ResourceKind
from tamtree_plugin_sdk.templating import (
    DEFAULT_NAMESPACES,
    KNOWN_NAMESPACES,
    TemplateError,
    placeholders,
    render_template,
)

SPEC: dict[str, Any] = {
    "kind": "custom.acme-tickets",
    "display_name": "Acme Tickets",
    "description": "Fetch tickets for a project",
    "category": "Bring your own",
    "params": [{"name": "project", "label": "Project", "type": "string", "required": True}],
    "credentials": [{"type": "api_key"}],
    "operation": {
        "url": "https://api.acme.example/v2/projects/{param.project}/tickets",
        "auth": {"kind": "bearer", "credential_field": "api_key"},
        "response": {"record_path": "data.items"},
    },
}


def _spec(**overrides: Any) -> DeclarativeNodeSpec:
    return DeclarativeNodeSpec.model_validate({**SPEC, **overrides})


# -- the resource ---------------------------------------------------------------


def test_node_is_a_resource_kind() -> None:
    assert "Node" in get_args(ResourceKind)
    envelope = ResourceEnvelope.model_validate(
        {"kind": "Node", "metadata": {"name": "acme-tickets"}, "spec": SPEC}
    )
    assert envelope.kind == "Node"


def test_both_declarative_specs_share_one_base() -> None:
    """D-H1's "every spec carries `version`" is structural now, not a docstring."""
    assert issubclass(DeclarativeNodeSpec, DeclarativeExtensionSpec)
    assert issubclass(KnowledgeSourceSpec, DeclarativeExtensionSpec)
    assert _spec().version == 1


# -- the name fence -------------------------------------------------------------


def test_a_node_type_must_be_namespaced() -> None:
    """A row that could be called `tamtree-nodes.slack` would read, in a stored
    flow, exactly like the shipped node it is not."""
    with pytest.raises(ValidationError, match=NODE_TYPE_PREFIX):
        _spec(kind="tamtree-nodes.slack")


def test_a_namespaced_name_may_not_nest_further() -> None:
    with pytest.raises(ValidationError, match="no further dots"):
        _spec(kind="custom.acme.tickets")


# -- the manifest the platform reads --------------------------------------------


def test_the_manifest_carries_the_fences() -> None:
    manifest = _spec().node_manifest()
    assert manifest.kind == "action"  # triggers are H8; ai_* ports are not planned
    assert [port.name for port in manifest.inputs] == ["main"]
    assert [(port.name, port.type) for port in manifest.outputs] == [
        ("main", "main"),
        ("error", "error"),
    ]
    assert manifest.tier == "declarative"
    assert manifest.name == "custom.acme-tickets"
    assert [param.name for param in manifest.params] == ["project"]


def test_the_manifest_version_tracks_the_spec_version() -> None:
    """What a flow pins as `type_version` (H1 data, DP-B/B5 mechanism)."""
    assert _spec(version=4).node_manifest().version == 4


def test_the_extension_manifest_is_probeable() -> None:
    """The generic runtime is the prober, so there is nothing to declare (H4)."""
    manifest = _spec().extension_manifest()
    assert manifest.supports_probe is True
    assert manifest.tier == "declarative"


# -- declared inputs ------------------------------------------------------------


def test_a_param_placeholder_must_name_a_declared_param() -> None:
    with pytest.raises(ValidationError, match="is not a declared param"):
        _spec(params=[])


def test_a_credential_placeholder_needs_a_declared_credential() -> None:
    with pytest.raises(ValidationError, match="declares no credential"):
        _spec(
            credentials=[],
            operation={
                "url": "https://api.acme.example/x",
                "headers": {"X-Key": "{credential.api_key}"},
            },
        )


# -- the `{item.*}` namespace (D-H5) --------------------------------------------


def test_an_item_placeholder_is_allowed_in_a_node_operation() -> None:
    spec = _spec(
        params=[],
        credentials=[],
        operation={"url": "https://api.acme.example/tickets/{item.id}", "per_item": True},
    )
    assert spec.node_manifest().http is not None


def test_an_item_placeholder_needs_per_item() -> None:
    """Without the fan-out there is no single item to resolve against."""
    with pytest.raises(ValidationError, match="per_item"):
        _spec(
            params=[],
            credentials=[],
            operation={"url": "https://api.acme.example/tickets/{item.id}"},
        )


def test_an_item_placeholder_is_refused_in_a_knowledge_source() -> None:
    """A knowledge source has no input item — the scope rule, at parse time."""
    with pytest.raises(ValidationError, match="not available here"):
        KnowledgeSourceSpec.model_validate(
            {
                "kind": "acme",
                "display_name": "Acme",
                "operation": {"url": "https://api.acme.example/{item.id}"},
                "records": {"id_key": "id", "embed_keys": ["body"]},
            }
        )


def test_an_item_placeholder_is_refused_in_a_dropdown() -> None:
    """A `load_options` operation runs in a config form, where no run is
    happening and no item exists."""
    with pytest.raises(ValidationError, match="not available here"):
        _spec(
            credentials=[],
            params=[
                {
                    "name": "board",
                    "label": "Board",
                    "type": "options",
                    "load_options": {
                        "operation": {"url": "https://api.acme.example/boards/{item.id}"},
                        "value_key": "id",
                        "label_key": "name",
                    },
                }
            ],
            operation={"url": "https://api.acme.example/x"},
        )


def test_a_deep_item_path_is_refused_rather_than_silently_missing() -> None:
    with pytest.raises(ValidationError, match="only one level"):
        _spec(
            params=[],
            credentials=[],
            operation={"url": "https://api.acme.example/{item.user.id}", "per_item": True},
        )


# -- the templating entry points ------------------------------------------------


def test_the_default_namespaces_are_the_two_every_spec_has() -> None:
    assert frozenset({"param", "credential"}) == DEFAULT_NAMESPACES
    assert DEFAULT_NAMESPACES | {"item"} == KNOWN_NAMESPACES
    with pytest.raises(TemplateError, match="not available here"):
        placeholders("{item.id}", where="url")


def test_rendering_an_item_field_resolves_against_the_payload() -> None:
    rendered = render_template(
        "/tickets/{item.id}",
        params={},
        item={"id": "abc"},
        namespaces=KNOWN_NAMESPACES,
        where="url",
    )
    assert rendered == "/tickets/abc"


def test_an_unresolved_item_field_is_an_error_never_an_empty_string() -> None:
    with pytest.raises(TemplateError, match="has no value"):
        render_template(
            "/tickets/{item.missing}",
            params={},
            item={"id": "abc"},
            namespaces=KNOWN_NAMESPACES,
            where="url",
        )


def test_item_values_carry_the_same_refusals_params_do() -> None:
    """Vendor data is no more trusted than config: a newline is refused here for
    exactly the reason it is refused there (header injection)."""
    with pytest.raises(TemplateError, match="newline"):
        render_template(
            "{item.name}",
            params={},
            item={"name": "a\r\nX-Evil: 1"},
            namespaces=KNOWN_NAMESPACES,
            where="headers['X']",
        )


# -- the trigger block (H8) -----------------------------------------------------

TRIGGER_SPEC: dict[str, Any] = {
    "kind": "custom.acme-new-tickets",
    "display_name": "New Acme ticket",
    "params": [{"name": "project", "label": "Project", "type": "string"}],
    "trigger": {
        "operation": {
            "url": "https://api.acme.example/v2/projects/{param.project}/tickets",
            "response": {"record_path": "data.items"},
        },
        "interval_s": 300,
        "dedupe_key": "id",
        "cursor": {
            "mode": "newest_seen",
            "record_field": "updated_at",
            "request_param": "since",
        },
    },
}


def _trigger(**overrides: Any) -> DeclarativeNodeSpec:
    return DeclarativeNodeSpec.model_validate({**TRIGGER_SPEC, **overrides})


def test_a_trigger_spec_materializes_a_trigger_node() -> None:
    manifest = _trigger().node_manifest()
    assert manifest.kind == "trigger"
    # A trigger is where a run starts, so it has no input — the shape every
    # shipped trigger node already has.
    assert manifest.inputs == []
    assert [port.name for port in manifest.outputs] == ["main"]
    assert manifest.tier == "declarative"


def test_a_spec_declares_exactly_one_of_operation_or_trigger() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        DeclarativeNodeSpec.model_validate({"kind": "custom.a", "display_name": "x"})
    with pytest.raises(ValidationError, match="exactly one"):
        _trigger(operation={"url": "https://api.acme.example/x"})


def test_a_trigger_requires_a_dedupe_key() -> None:
    """There is no keyless trigger: without a stable key the runtime hashes the
    whole record and re-fires whenever any field changes."""
    with pytest.raises(ValidationError):
        DeclarativeNodeSpec.model_validate(
            {
                "kind": "custom.a",
                "display_name": "x",
                "trigger": {"operation": {"url": "https://api.acme.example/x"}},
            }
        )


def test_a_trigger_refuses_per_item() -> None:
    """A poll runs once per fire — there are no input items to run per."""
    with pytest.raises(ValidationError, match="per_item has no meaning"):
        _trigger(
            trigger={
                "operation": {"url": "https://api.acme.example/x", "per_item": True},
                "dedupe_key": "id",
            }
        )


def test_a_watermark_needs_both_ends() -> None:
    with pytest.raises(ValidationError, match="requires request_param"):
        _trigger(
            trigger={
                "operation": {"url": "https://api.acme.example/x"},
                "dedupe_key": "id",
                "cursor": {"mode": "newest_seen", "record_field": "updated_at"},
            }
        )


def test_a_trigger_operation_has_no_item_namespace() -> None:
    """It runs once per fire, so `{item.*}` could never resolve — refused at
    parse rather than discovered on the first poll."""
    with pytest.raises(ValidationError, match="not available here"):
        _trigger(
            trigger={
                "operation": {"url": "https://api.acme.example/{item.id}"},
                "dedupe_key": "id",
            }
        )


def test_a_trigger_still_checks_its_declared_params() -> None:
    with pytest.raises(ValidationError, match="is not a declared param"):
        _trigger(params=[])


def test_backfill_is_not_expressible() -> None:
    """The approved v1 shape has no opt-in: the first poll baselines, always."""
    with pytest.raises(ValidationError):
        _trigger(
            trigger={
                "operation": {"url": "https://api.acme.example/x"},
                "dedupe_key": "id",
                "backfill": True,
            }
        )
