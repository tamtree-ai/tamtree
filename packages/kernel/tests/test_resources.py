"""Contract-test base for the §17.9 template manifest model (`tamtree_kernel.resources`).

Append-only guarantee (§20.3): fields added in later releases are optional with
defaults, so a manifest authored against an earlier schema still validates.
"""

import warnings

import pytest
from pydantic import ValidationError
from tamtree_kernel import TemplateManifest, TemplateRequires
from tamtree_plugin_sdk import ManifestWarning


def _manifest(**meta: object) -> TemplateManifest:
    return TemplateManifest.model_validate({"metadata": {"name": "acme-suite", **meta}})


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
        TemplateRequires.model_validate({"knowledge": [{"slot": "docs", "embedder": "missing"}]})


# -- A1: `metadata.catalog` (catalog spec §1) ------------------------------------

FULL_CATALOG_BLOCK = {
    "title": "Invoice chaser",
    "category": "finance",
    "integrations": ["stripe", "gmail"],
    "primitives": ["pipeline", "agent"],
    "tags": ["dunning", "accounts-receivable"],
    "summary": "Chases overdue invoices without sounding like a robot.",
    "author": {"name": "Tamtree", "url": "https://tamtree.dev"},
    "license": "Apache-2.0",
    "homepage": "https://github.com/example/invoice-chaser",
    "setup_minutes": 10,
}


def test_full_catalog_block_round_trips() -> None:
    manifest = _manifest(catalog=FULL_CATALOG_BLOCK)
    assert manifest.metadata.catalog is not None
    assert manifest.metadata.catalog.category == "finance"
    reparsed = TemplateManifest.model_validate(manifest.model_dump(by_alias=True))
    assert reparsed == manifest


def test_manifest_without_catalog_block_still_valid() -> None:
    """A1 append-only: a manifest with no `catalog` block parses unchanged."""
    manifest = _manifest()
    assert manifest.metadata.catalog is None


def test_catalog_unknown_key_names_the_key() -> None:
    with pytest.raises(ValidationError, match="bogus_field"):
        _manifest(catalog={"bogus_field": "x"})


def test_catalog_bad_category_names_the_closed_set() -> None:
    with pytest.raises(ValidationError, match="finance"):
        _manifest(catalog={"category": "not-a-real-category"})


def test_catalog_bad_integration_names_the_closed_set() -> None:
    with pytest.raises(ValidationError, match="slack"):
        _manifest(catalog={"integrations": ["not-a-real-integration"]})


def test_catalog_screenshots_must_be_empty() -> None:
    with pytest.raises(ValidationError, match="reserved"):
        _manifest(catalog={"screenshots": ["https://example.com/x.png"]})


def test_catalog_too_many_tags_rejected() -> None:
    with pytest.raises(ValidationError, match="<= 8"):
        _manifest(catalog={"tags": [f"tag-{i}" for i in range(9)]})


def test_catalog_setup_minutes_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError, match=r"1\.\.120"):
        _manifest(catalog={"setup_minutes": 0})


def test_catalog_author_url_must_be_https() -> None:
    with pytest.raises(ValidationError, match="https://"):
        _manifest(catalog={"author": {"name": "Acme", "url": "http://acme.example"}})


def test_catalog_license_warns_but_does_not_refuse() -> None:
    with pytest.warns(ManifestWarning, match="not a recognizable SPDX identifier"):
        manifest = _manifest(catalog={"license": "not spdx!"})
    assert manifest.metadata.catalog is not None
    assert manifest.metadata.catalog.license == "not spdx!"
