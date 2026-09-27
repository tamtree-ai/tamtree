"""§17.2: a plugin's bundled brand icon is resolved and validated at load."""

from collections.abc import Iterable
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk.groups import GROUP_NODES

DATA = Path(__file__).parent / "data"

ICON_EP = EntryPoint(name="icon", value="tamtree_icon:NODES", group=GROUP_NODES)


def _registry(monkeypatch: pytest.MonkeyPatch, attr: str = "NODES") -> PluginRegistry:
    monkeypatch.syspath_prepend(str(DATA / "icon_plugin"))
    entry_point = EntryPoint(name="icon", value=f"tamtree_icon:{attr}", group=GROUP_NODES)

    def provider() -> Iterable[EntryPoint]:
        return [entry_point]

    registry = PluginRegistry()
    registry.discover(provider)
    return registry


def test_a_bundled_icon_is_read_and_served_from_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = _registry(monkeypatch)
    icon = registry.icon(GROUP_NODES, "acme.iconed")
    assert icon is not None
    assert icon.svg.startswith(b"<svg")
    assert b"#0A66C2" in icon.svg
    assert len(icon.digest) == 16


def test_declaring_no_icon_is_not_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """The common case: most nodes have no mark and fall back in the palette."""
    registry = _registry(monkeypatch)
    assert registry.icon(GROUP_NODES, "acme.plain") is None


def test_an_unknown_extension_has_no_icon(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _registry(monkeypatch)
    assert registry.icon(GROUP_NODES, "acme.nonexistent") is None


@pytest.mark.parametrize(
    ("attr", "match"),
    [
        ("HostileNode", "unservable icon"),
        ("MissingIconNode", "not in package"),
        ("EscapingNode", "may not escape"),
    ],
)
def test_a_bad_icon_refuses_the_boot_naming_the_plugin(
    monkeypatch: pytest.MonkeyPatch, attr: str, match: str
) -> None:
    """A broken icon fails the boot, not a render weeks later."""
    with pytest.raises(PluginRefusedError, match=match):
        _registry(monkeypatch, attr)


def test_the_refusal_names_the_offending_node(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(PluginRefusedError) as excinfo:
        _registry(monkeypatch, "HostileNode")
    message = str(excinfo.value)
    assert "acme.hostile" in message
    assert "tamtree-icon" in message
