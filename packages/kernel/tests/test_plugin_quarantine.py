"""knowledge-plugins B4 (ADR D3): a plugin that crashes on load is quarantined;
a refused plugin still stops boot.

Each case writes a throwaway plugin package to `tmp_path` and discovers it
through a hand-built entry point, so the real loader runs end to end.
"""

import textwrap
from importlib.metadata import EntryPoint
from pathlib import Path

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk.groups import GROUP_KNOWLEDGE_PROVIDERS


def _plugin(root: Path, package: str, *, kinds: str, body: str) -> None:
    (root / package).mkdir(parents=True)
    (root / package / "__init__.py").write_text(textwrap.dedent(body))
    (root / package / "tamtree-plugin.toml").write_text(
        textwrap.dedent(
            f"""\
            [plugin]
            name = "{package.replace("_", "-")}"
            version = "1.2.3"
            kinds = {kinds}

            [contracts]
            sdk = "^2.0"
            """
        )
    )


_PROVIDER = """
    from typing import ClassVar
    from tamtree_plugin_sdk.testing import InMemoryKnowledgeProvider

    class Provider(InMemoryKnowledgeProvider):
        name: ClassVar[str] = "{name}"
"""


def _registry(*entry_points: EntryPoint, strict: bool = False) -> PluginRegistry:
    registry = PluginRegistry(strict=strict)
    registry.discover(lambda: list(entry_points))
    return registry


def test_a_crash_inside_register_is_rolled_back_and_quarantined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _plugin(
        tmp_path,
        "qp_crashy",
        kinds='["plugin", "knowledge_provider"]',
        body=_PROVIDER.format(name="crashy")
        + """
    def register(registrar):
        registrar.register("tamtree.knowledge_providers", "crashy", Provider())
        raise RuntimeError("vendor client exploded")
""",
    )
    _plugin(
        tmp_path,
        "qp_healthy",
        kinds='["knowledge_provider"]',
        body=_PROVIDER.format(name="healthy"),
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    registry = _registry(
        EntryPoint(name="crashy", value="qp_crashy:register", group="tamtree.plugins"),
        EntryPoint(name="healthy", value="qp_healthy:Provider", group=GROUP_KNOWLEDGE_PROVIDERS),
    )
    assert set(registry.knowledge_providers()) == {"healthy"}, "the half-registration is gone"
    failed = registry.failed()["qp-crashy"]
    assert "vendor client exploded" in failed.error
    assert (failed.version, failed.kinds) == ("1.2.3", ("plugin", "knowledge_provider"))
    assert len(failed.traceback_digest) == 12
    assert "qp-crashy" not in registry.plugins()
    assert "qp-healthy" in registry.plugins()


def test_an_import_failure_is_quarantined(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _plugin(
        tmp_path,
        "qp_noclient",
        kinds='["knowledge_provider"]',
        body="import a_vendor_sdk_that_is_not_installed\n",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    registry = _registry(
        EntryPoint(name="noclient", value="qp_noclient:Provider", group=GROUP_KNOWLEDGE_PROVIDERS)
    )
    assert "ModuleNotFoundError" in registry.failed()["qp-noclient"].error
    assert registry.knowledge_providers() == {}


def test_a_quarantined_plugin_loses_what_its_other_entry_points_registered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin is one unit: half of it registered is worse than none."""
    _plugin(
        tmp_path,
        "qp_twohalves",
        kinds='["plugin", "knowledge_provider"]',
        body=_PROVIDER.format(name="half")
        + """
    def register(registrar):
        raise RuntimeError("second half broke")
""",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    registry = _registry(
        EntryPoint(name="half", value="qp_twohalves:Provider", group=GROUP_KNOWLEDGE_PROVIDERS),
        EntryPoint(name="rest", value="qp_twohalves:register", group="tamtree.plugins"),
    )
    assert registry.knowledge_providers() == {}
    assert "qp-twohalves" in registry.failed()


def test_a_refusal_still_stops_boot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Undeclared kind: a refusal, never a quarantine."""
    _plugin(tmp_path, "qp_undeclared", kinds='["node"]', body=_PROVIDER.format(name="sneaky"))
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(PluginRefusedError, match="knowledge_provider"):
        _registry(
            EntryPoint(
                name="sneaky", value="qp_undeclared:Provider", group=GROUP_KNOWLEDGE_PROVIDERS
            )
        )


def test_a_non_conforming_registration_is_a_refusal_not_a_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _plugin(
        tmp_path,
        "qp_wrongshape",
        kinds='["plugin", "knowledge_provider"]',
        body="""
    def register(registrar):
        registrar.register("tamtree.knowledge_providers", "wrong", object())
""",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(PluginRefusedError, match="KnowledgeProvider"):
        _registry(EntryPoint(name="wrong", value="qp_wrongshape:register", group="tamtree.plugins"))


def test_strict_mode_lets_a_crash_stop_boot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _plugin(
        tmp_path,
        "qp_strict",
        kinds='["plugin"]',
        body="""
    def register(registrar):
        raise RuntimeError("boom")
""",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(RuntimeError, match="boom"):
        _registry(
            EntryPoint(name="strict", value="qp_strict:register", group="tamtree.plugins"),
            strict=True,
        )
