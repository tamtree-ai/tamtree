"""Contract-test base for the §17.9 template manifest model (`tamtree_sdk.resources`).

Append-only guarantee (§20.3): fields added in later releases are optional with
defaults, so a manifest authored against an earlier schema still validates.
"""

import warnings

import pytest
from pydantic import ValidationError
from tamtree_sdk import ManifestWarning, TemplateManifest, TemplateRequires


def _manifest(**meta: object) -> TemplateManifest:
    return TemplateManifest.model_validate(
        {"metadata": {"name": "acme-suite", **meta}}
    )


def test_manifest_without_lifecycle_fields_still_valid() -> None:
    """A1 append-only: pre-R10 template.yaml (no license/publisher) validates unchanged."""
    manifest = _manifest()
    assert manifest.metadata.license is None
    assert manifest.metadata.publisher is None
    assert manifest.metadata.homepage is None
    assert manifest.metadata.repository is None


def test_lifecycle_fields_round_trip() -> None:
    manifest = _manifest(
        license="Apache-2.0",
        publisher="acme",
        homepage="https://acme.example",
        repository="https://github.com/acme/acme-suite",
    )
    assert manifest.metadata.license == "Apache-2.0"
    assert manifest.metadata.publisher == "acme"
    # re-serialize identically (round-trip identity, §13)
    reparsed = TemplateManifest.model_validate(manifest.model_dump(by_alias=True))
    assert reparsed == manifest


def test_malformed_license_warns_but_does_not_refuse() -> None:
    with pytest.warns(ManifestWarning, match="not a recognizable SPDX identifier"):
        manifest = _manifest(license="not spdx!")
    assert manifest.metadata.license == "not spdx!"  # warn-only: still parses


def test_spdx_expression_does_not_warn() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", ManifestWarning)
        manifest = _manifest(license="MIT")
    assert manifest.metadata.license == "MIT"


# -- A2: `requires` v2 external dependency slots --------------------------------

# The worked YAML block from gap-analysis §DP-D.
WORKED_REQUIRES = {
    "credentials": [{"type": "slack_api", "slot": "notifications"}],
    "models": [
        {"capability": "chat+tools", "slot": "primary"},
        {"capability": "embeddings", "slot": "embedder"},
    ],
    "plugins": [{"name": "tamtree-nodes-jira", "contracts": {"sdk": "^1.0"}}],
    "mcp": [
        {
            "slot": "crm",
            "description": "CRM lookup/update",
            "tools": ["lookup_customer", "update_ticket"],
        }
    ],
    "knowledge": [
        {
            "slot": "product-docs",
            "description": "Product documentation KB",
            "embedder": "embedder",
        }
    ],
}


def test_worked_requires_block_parses_and_round_trips() -> None:
    requires = TemplateRequires.model_validate(WORKED_REQUIRES)
    assert requires.mcp[0].slot == "crm"
    assert requires.mcp[0].tools == ["lookup_customer", "update_ticket"]
    assert requires.knowledge[0].slot == "product-docs"
    assert requires.knowledge[0].embedder == "embedder"
    # re-serializes identically (round-trip identity)
    assert requires.model_dump(exclude_defaults=True) == WORKED_REQUIRES


def test_requires_without_v2_families_still_valid() -> None:
    """Append-only: a pre-v2 requires (no mcp/knowledge) validates unchanged."""
    requires = TemplateRequires.model_validate(
        {"models": [{"capability": "chat", "slot": "primary"}]}
    )
    assert requires.mcp == []
    assert requires.knowledge == []


def test_duplicate_slot_across_families_rejected() -> None:
    with pytest.raises(ValidationError, match="unique across all requirement families"):
        TemplateRequires.model_validate(
            {
                "credentials": [{"type": "slack_api", "slot": "shared"}],
                "mcp": [{"slot": "shared"}],
            }
        )


def test_knowledge_embedder_must_reference_a_model_slot() -> None:
    with pytest.raises(ValidationError, match="not a declared model slot"):
        TemplateRequires.model_validate(
            {"knowledge": [{"slot": "docs", "embedder": "missing"}]}
        )
