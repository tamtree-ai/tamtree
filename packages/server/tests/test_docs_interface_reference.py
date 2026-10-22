"""G10 — `docs/developer-guide/package/extension-contracts.md` cannot drift from the Protocols.

The guide's one worked example (`GuardrailDetector`) had already rotted relative
to the code by the time the reference was written, which is the argument for
checking the page instead of maintaining it by discipline. Two failure modes are
covered: a documented member list that no longer matches
`protocol.__protocol_attrs__`, and a family or hook added without a reference
entry at all — the second being the one nobody notices.

The page is hand-written rather than generated: a generator would have to render
signatures too, and a signature block is prose as much as it is code. So the
drift check is on member *names*, which is the part a machine can own.

The page moved from `docs/plugins.md` when the extension documentation was
consolidated; the check is unchanged, because what it pins is the reference
table's shape, not its address.
"""

import re
from pathlib import Path

import pytest
from tamtree_kernel.registry import _FAMILY_PROTOCOLS, _HOOK_PROTOCOLS
from tamtree_plugin_sdk.groups import GROUP_CREDENTIAL_TYPES, GROUP_TOOLS
from tamtree_plugin_sdk.tools import ToolRuntime

PAGE = (
    Path(__file__).resolve().parents[3]
    / "docs"
    / "developer-guide"
    / "package"
    / "extension-contracts.md"
)
TEXT = PAGE.read_text()

# Everything with a Protocol to document. `tamtree.tools` is absent from
# `_FAMILY_PROTOCOLS` — it is the one live family with no boot-time check — so it
# is added here explicitly rather than silently skipped.
DOCUMENTED_PROTOCOLS: dict[str, type] = {**_FAMILY_PROTOCOLS, GROUP_TOOLS: ToolRuntime}


def _row(key: str) -> str:
    """The reference row whose first cell is `key`, as raw markdown."""
    pattern = rf"^\| `{re.escape(key)}` \|(.*)$"
    matches = re.findall(pattern, TEXT, flags=re.MULTILINE)
    assert len(matches) == 1, f"expected exactly one reference row for {key!r}, got {len(matches)}"
    return str(matches[0])


def _members(row: str) -> set[str]:
    """The `Members` cell — backticked names, or `—` for a family with none."""
    cells = [cell.strip() for cell in row.split("|")]
    members_cell = cells[1] if len(cells) > 3 else ""
    return set(re.findall(r"`([a-z_]+)`", members_cell))


@pytest.mark.parametrize("group", sorted(DOCUMENTED_PROTOCOLS))
def test_a_familys_documented_members_match_its_protocol(group: str) -> None:
    protocol = DOCUMENTED_PROTOCOLS[group]
    expected = set(protocol.__protocol_attrs__)  # type: ignore[attr-defined]
    assert _members(_row(group)) == expected, (
        f"{group} documents the wrong members for {protocol.__name__}"
    )


@pytest.mark.parametrize("hook", sorted(_HOOK_PROTOCOLS))
def test_a_hooks_documented_members_match_its_protocol(hook: str) -> None:
    protocol = _HOOK_PROTOCOLS[hook]
    expected = set(protocol.__protocol_attrs__)  # type: ignore[attr-defined]
    assert _members(_row(hook)) == expected, (
        f"hook {hook} documents the wrong members for {protocol.__name__}"
    )


@pytest.mark.parametrize("group", sorted(DOCUMENTED_PROTOCOLS))
def test_every_family_names_its_protocol_and_contract_base(group: str) -> None:
    row = _row(group)
    protocol = DOCUMENTED_PROTOCOLS[group]
    assert f"`{protocol.__name__}`" in row
    assert f"`{protocol.__name__}Contract`" in row or "*(none)*" in row


def test_the_data_only_family_is_covered_too() -> None:
    """`tamtree.credential_types` has no Protocol, which is exactly why a reader
    needs the page to say so rather than to omit the row."""
    row = _row(GROUP_CREDENTIAL_TYPES)
    assert "none" in row and "data" in row


def test_tools_is_documented_as_having_no_boot_check() -> None:
    """The honest note. Implying parity here would send an author looking for a
    boot error that never arrives."""
    assert "`tamtree.tools` gets no boot check" in TEXT


def test_both_traps_are_documented() -> None:
    """The reference serves the author debugging a failure; the scaffold serves
    the one starting fresh. Both have to carry these."""
    assert "async_generator can't be used in 'await'" in TEXT
    assert "canonical-id families need an explicit `name`" in TEXT
