"""Fixture: a plugin contributing a credential type — data, not an implementation."""

from tamtree_plugin_sdk import CredentialFieldSpec, CredentialTypeSpec

ACME_API = CredentialTypeSpec(
    type="acme_api",
    display_name="Acme API",
    description="Token for the Acme API.",
    auth_kind="bearer",
    fields=[CredentialFieldSpec(name="token", label="Token", secret=True)],
)
