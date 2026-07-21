"""Contract-test base for the §17.9 template manifest model (`tamtree_sdk.resources`).

Append-only guarantee (§20.3): fields added in later releases are optional with
defaults, so a manifest authored against an earlier schema still validates.
"""

import warnings

import pytest
from tamtree_sdk import ManifestWarning, TemplateManifest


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
