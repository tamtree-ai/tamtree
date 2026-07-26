"""G5 — a `KnowledgeSource` travels through the template pipeline.

The A2 slot lint, the §17.9 secret scan, and the two rules that meet awkwardly in
this resource: its `operation.url` *is* a literal endpoint (it is the dependency
declaration, not a reference to one), while a literal token in `operation.headers`
is exactly the authoring mistake the secret scan exists to catch.
"""

from typing import Any

import pytest
from tamtree_sdk import (
    ResourceEnvelope,
    ResourceMeta,
    TemplateManifest,
    TemplateMeta,
    TemplateSpec,
)
from tamtree_server.template_io import (
    TemplateError,
    TemplatePackage,
    lint_external_slot_refs,
    scan_package_for_secrets,
)

_SPEC: dict[str, Any] = {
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


def _package(spec: dict[str, Any], kind: str = "KnowledgeSource") -> TemplatePackage:
    return TemplatePackage(
        manifest=TemplateManifest(metadata=TemplateMeta(name="acme"), spec=TemplateSpec()),
        resources=[
            (
                "knowledge-sources/acme-tickets.yaml",
                ResourceEnvelope(
                    kind=kind,  # type: ignore[arg-type]
                    metadata=ResourceMeta(name="acme-tickets"),
                    spec=spec,
                ),
            )
        ],
    )


# -- the A2 slot lint ----------------------------------------------------------


def test_a_declarative_sources_own_endpoint_passes_the_slot_lint() -> None:
    """The A2 ban on raw endpoints applies to a resource *referencing* a
    dependency by slot, not to the dependency's own declaration. Get this
    backwards and every declarative source fails validation."""
    lint_external_slot_refs(_package(_SPEC))


def test_a_knowledge_source_may_still_not_embed_an_mcp_endpoint() -> None:
    """Only the `operation` subtree is exempt — the rest is linted as normal."""
    spec = {**_SPEC, "mcp_server": "https://mcp.acme.example"}
    with pytest.raises(TemplateError) as excinfo:
        lint_external_slot_refs(_package(spec))
    assert excinfo.value.code == "external_ref_not_a_slot"


def test_the_exemption_does_not_leak_to_other_kinds() -> None:
    """A Flow with an `operation.url` gets no such pass."""
    spec = {"operation": {"knowledge_url": "https://kb.acme.example"}}
    with pytest.raises(TemplateError):
        lint_external_slot_refs(_package(spec, kind="Flow"))


# -- the secret scan -----------------------------------------------------------


def test_a_credential_placeholder_passes_the_secret_scan() -> None:
    """`{credential.*}` is the correct way to author auth — it must not read as
    secret material, or the right answer would be unshippable."""
    spec = {
        **_SPEC,
        "operation": {**_SPEC["operation"], "headers": {"X-Key": "{credential.api_key}"}},
    }
    scan_package_for_secrets(_package(spec))


def test_a_literal_token_in_operation_headers_is_caught() -> None:
    """The obvious authoring mistake: pasting the working token into the spec."""
    spec = {
        **_SPEC,
        "operation": {
            **_SPEC["operation"],
            "headers": {"Authorization": "Bearer sk-live-Xy8Qw3rTn0PbV6mLz1KdE7aJhU4sGf2C"},
        },
    }
    with pytest.raises(TemplateError) as excinfo:
        scan_package_for_secrets(_package(spec))
    assert excinfo.value.code == "secret_material_found"


def test_an_aws_key_in_a_query_value_is_caught_too() -> None:
    spec = {
        **_SPEC,
        "operation": {**_SPEC["operation"], "query": {"key": "AKIAIOSFODNN7EXAMPLE"}},
    }
    with pytest.raises(TemplateError):
        scan_package_for_secrets(_package(spec))
