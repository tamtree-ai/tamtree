"""§17.8 family capability matrix — the machine-readable half must stay total."""

from typing import get_args

from tamtree_plugin_sdk.groups import (
    ENTRY_POINT_GROUPS,
    GROUP_KNOWLEDGE_SOURCES,
    GROUP_MODEL_PROVIDERS,
    GROUP_NODES,
    GROUP_PLUGINS,
    GROUP_VECTOR_STORES,
    RESERVED_ENTRY_POINT_GROUPS,
)
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS, ExtensionTier


def test_every_entry_point_group_declares_its_tiers() -> None:
    """No family may be left unstated — a new group without a row fails here."""
    assert set(SUPPORTED_TIERS) | RESERVED_ENTRY_POINT_GROUPS | {GROUP_PLUGINS} == (
        ENTRY_POINT_GROUPS
    )


def test_no_group_is_declared_in_two_places() -> None:
    """A group is an extension family, a reserved group, or the hook carrier — never two."""
    assert not (set(SUPPORTED_TIERS) & RESERVED_ENTRY_POINT_GROUPS)
    assert GROUP_PLUGINS not in SUPPORTED_TIERS


def test_every_family_supports_at_least_one_tier() -> None:
    for group, tiers in SUPPORTED_TIERS.items():
        assert tiers, f"{group!r} declares no authoring tier"


def test_tiers_are_drawn_from_the_extension_tier_literal() -> None:
    valid = set(get_args(ExtensionTier))
    for group, tiers in SUPPORTED_TIERS.items():
        assert set(tiers) <= valid, f"{group!r} declares unknown tier(s) {set(tiers) - valid}"


def test_model_providers_declares_no_tier() -> None:
    """D9: chat is a `ModelProfile` over LiteLLM; the group stays reserved."""
    assert GROUP_MODEL_PROVIDERS not in SUPPORTED_TIERS
    assert GROUP_MODEL_PROVIDERS in RESERVED_ENTRY_POINT_GROUPS


def test_known_rows_match_the_documented_matrix() -> None:
    assert SUPPORTED_TIERS[GROUP_NODES] == frozenset({"declarative", "code"})
    assert SUPPORTED_TIERS[GROUP_KNOWLEDGE_SOURCES] == frozenset({"declarative", "code"})
    assert SUPPORTED_TIERS[GROUP_VECTOR_STORES] == frozenset({"code"})


# The prose half (the documented matrix) is checked in tamtree-ai/tamtree-docs,
# `tests/test_extension_contracts.py`: the public architecture page carries the
# matrix since the spec left this repo (2026-11-30).
