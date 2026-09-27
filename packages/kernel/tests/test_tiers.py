"""§17.8 family capability matrix — the machine-readable half must stay total."""

from pathlib import Path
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


# -- the prose half (H2) -------------------------------------------------------

_ARCHITECTURE = Path(__file__).resolve().parents[3] / "docs" / "architecture.md"


def _matrix() -> str:
    """The §17.8 family capability matrix, as text."""
    doc = _ARCHITECTURE.read_text(encoding="utf-8")
    start = doc.index("**Family capability matrix**")
    return doc[start : doc.index("#### `ExtensionManifest`", start)]


def test_the_documented_matrix_states_triggers() -> None:
    """Triggers are a `NodeManifest.kind`, not an entry-point group, so no
    `SUPPORTED_TIERS` row can cover them — and the matrix's own rule 1 (no family
    unstated) is violated by omission if the prose drops the row too. A substring
    check, so removing it without a decision fails CI rather than passing quietly.
    """
    matrix = _matrix()
    assert "| Trigger node |" in matrix
    assert 'kind: "trigger"' in matrix or 'kind: `"trigger"`' in matrix


def test_the_trigger_row_no_longer_says_the_declarative_half_is_unspecced() -> None:
    """H8 shipped the declarative half, so the row that recorded its absence must
    not outlive it. The honest failure mode of a matrix is a row that still reads
    plausibly after the thing it described changed — this catches exactly that,
    in the one row DP-H moved.

    It also asserts the exclusions are named: a row claiming ✅ without saying
    what is *not* in it would overstate as badly as the old one understated.
    """
    row = next(line for line in _matrix().splitlines() if line.startswith("| Trigger node |"))
    assert "not yet specced" not in row
    assert "❌ declarative" not in row
    assert "dedupe_key" in row
    assert "No REST hooks" in row


def test_the_documented_matrix_carries_the_cross_tier_parity_rule() -> None:
    """Rule 3 (H2/U2): silent divergence is how two tiers become a fork."""
    assert "Cross-tier parity is stated, never assumed" in _matrix()
