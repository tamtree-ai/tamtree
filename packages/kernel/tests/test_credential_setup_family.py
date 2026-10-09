"""§7 credential setup — `tamtree.credential_setup`, the family that computes a
credential type's setup guidance (ADR 0008).

As for every family, the contract base is run against a conforming dummy *and*
against broken ones, so a base that silently asserts nothing cannot pass here.
"""

from typing import ClassVar

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import (
    CredentialSetupProvider,
    LinkBlock,
    SetupBlock,
    SetupContext,
    TextBlock,
)
from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS, GROUP_CREDENTIAL_SETUP
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import CredentialSetupProviderContract, FakeSetupContext
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS


class DummySetup:
    name: ClassVar[str] = "dummy"
    credential_types: ClassVar[tuple[str, ...]] = ("acme",)

    async def render(self, ctx: SetupContext, step_id: str, choice: str | None) -> list[SetupBlock]:
        if step_id != "connect":
            return []
        return [
            TextBlock(body=f"Account {ctx.public_fields.get('account', '?')}, plan {choice}."),
            LinkBlock(label="Console", url="https://acme.example/keys"),
        ]


class TestDummySetup(CredentialSetupProviderContract):
    def make_provider(self) -> CredentialSetupProvider:
        return DummySetup()

    def make_context(self) -> SetupContext:
        return FakeSetupContext(credential_type="acme", public_fields={"account": "a-1"})

    def steps(self) -> list[tuple[str, str | None]]:
        return [("connect", None), ("connect", "pro")]


# -- the contract fires ----------------------------------------------------------


class _LeaksTheSecret(DummySetup):
    async def render(self, ctx: SetupContext, step_id: str, choice: str | None) -> list[SetupBlock]:
        return [TextBlock(body="the token is sk-live-123")]


class _RaisesOnUnknownStep(DummySetup):
    async def render(self, ctx: SetupContext, step_id: str, choice: str | None) -> list[SetupBlock]:
        if step_id != "connect":
            raise KeyError(step_id)
        return await super().render(ctx, step_id, choice)


async def test_the_contract_catches_a_rendered_secret() -> None:
    class Suite(TestDummySetup):
        def make_provider(self) -> CredentialSetupProvider:
            return _LeaksTheSecret()

        def secret_values(self) -> list[str]:
            return ["sk-live-123"]

    with pytest.raises(AssertionError, match="secret"):
        await Suite().test_never_returns_a_secret()


async def test_the_contract_catches_an_unknown_step_that_raises() -> None:
    class Suite(TestDummySetup):
        def make_provider(self) -> CredentialSetupProvider:
            return _RaisesOnUnknownStep()

    with pytest.raises(KeyError):
        await Suite().test_an_unknown_step_renders_nothing()


# -- the group -----------------------------------------------------------------


def test_the_group_is_standardized_kinded_and_code_only() -> None:
    """Code only: a type's steps and static guidance are already data on its
    `CredentialTypeSpec`, so the declarative tier has them without this group."""
    assert GROUP_CREDENTIAL_SETUP in ENTRY_POINT_GROUPS
    assert KIND_BY_GROUP[GROUP_CREDENTIAL_SETUP] == "credential_setup"
    assert SUPPORTED_TIERS[GROUP_CREDENTIAL_SETUP] == frozenset({"code"})


def test_a_provider_registers_and_is_looked_up() -> None:
    registry = PluginRegistry()
    registry.register(GROUP_CREDENTIAL_SETUP, "dummy", DummySetup(), plugin="p")
    assert isinstance(registry.credential_setup_providers()["dummy"], DummySetup)


def test_a_provider_without_render_is_refused_at_boot() -> None:
    class NotAProvider:
        name: ClassVar[str] = "broken"
        credential_types: ClassVar[tuple[str, ...]] = ("acme",)

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="CredentialSetupProvider"):
        registry.register(GROUP_CREDENTIAL_SETUP, "broken", NotAProvider(), plugin="p")
