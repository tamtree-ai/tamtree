"""G6 / D-G6 — the credential-type merge and its boot-time clash refusal.

No database needed: the merge is over the built-in dict and the registry.
"""

import pytest
from tamtree_sdk import CredentialFieldSpec, CredentialTypeSpec, PluginRegistry
from tamtree_sdk.groups import GROUP_CREDENTIAL_TYPES
from tamtree_server.credential_types import (
    CREDENTIAL_TYPES,
    CredentialTypeClash,
    merged_credential_types,
    refuse_credential_type_clashes,
)


def _spec(type_: str) -> CredentialTypeSpec:
    return CredentialTypeSpec(
        type=type_,
        display_name=type_.title(),
        description="",
        auth_kind="bearer",
        fields=[CredentialFieldSpec(name="token", label="Token", secret=True)],
    )


def _registry_with(*types: str) -> PluginRegistry:
    registry = PluginRegistry()
    for index, type_ in enumerate(types):
        registry.register(
            GROUP_CREDENTIAL_TYPES, type_, _spec(type_), plugin=f"tamtree-vendor-{index}"
        )
    return registry


def test_the_built_ins_are_returned_with_no_registry() -> None:
    assert merged_credential_types() == CREDENTIAL_TYPES
    assert "api_key" in merged_credential_types()


def test_a_contributed_type_joins_the_listing() -> None:
    merged = merged_credential_types(_registry_with("pinecone_api_key"))
    assert merged["pinecone_api_key"].display_name == "Pinecone_Api_Key"
    assert "api_key" in merged  # built-ins are not displaced


def test_built_ins_come_first_so_the_picker_stays_stable() -> None:
    merged = merged_credential_types(_registry_with("zzz_vendor"))
    assert list(merged)[: len(CREDENTIAL_TYPES)] == list(CREDENTIAL_TYPES)
    assert list(merged)[-1] == "zzz_vendor"


def test_a_declarative_contribution_merges_the_same_way() -> None:
    """Either carrier expresses a credential type fully — the merge is the same."""
    merged = merged_credential_types(None, declarative=[_spec("acme_api")])
    assert "acme_api" in merged and "api_key" in merged


def test_a_contribution_that_shadows_a_built_in_stops_the_boot() -> None:
    """Not last-write-wins: a shadowed type would store a user's secret in a
    differently-shaped record than the form they filled in."""
    registry = _registry_with("api_key")
    with pytest.raises(CredentialTypeClash) as excinfo:
        refuse_credential_type_clashes(registry)
    message = str(excinfo.value)
    assert "api_key" in message
    assert "tamtree-vendor-0" in message  # names the contributor, so it is fixable


def test_a_clean_registry_passes_the_boot_check() -> None:
    refuse_credential_type_clashes(_registry_with("pinecone_api_key"))


def test_an_empty_registry_passes_the_boot_check() -> None:
    refuse_credential_type_clashes(PluginRegistry())
