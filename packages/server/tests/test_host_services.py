"""G3 — `ServerHostServices`: the settings allowlist and the `database` gate.

No database needed: `setting()` reads `Settings`, and the `db()` gate is a
manifest check that refuses before touching the engine. `credential()` and
`ledger()` are covered where their backing pieces already have a live engine.
"""

from collections.abc import Iterable
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any

import pytest
from tamtree_sdk import PluginRefusedError, PluginRegistry
from tamtree_sdk.host import HostServices
from tamtree_server.host_services import SETTING_ALLOWLIST, ServerHostServices
from tamtree_server.settings import Settings

DATA = Path(__file__).parent / "data"

DB_EP = EntryPoint(name="dbplugin", value="tamtree_dbplugin:register", group="tamtree.plugins")
NODB_EP = EntryPoint(
    name="nodbplugin", value="tamtree_nodbplugin:register", group="tamtree.plugins"
)

_SECRET_SHAPED = ("KEY", "SECRET", "TOKEN", "PASSWORD", "DSN")


def _host(**overrides: Any) -> ServerHostServices:
    settings = Settings(**overrides)
    return ServerHostServices(settings=settings, engine=object())  # type: ignore[arg-type]


# -- the protocol --------------------------------------------------------------


def test_server_host_satisfies_the_protocol() -> None:
    assert isinstance(_host(), HostServices)


def test_registry_host_is_none_by_default() -> None:
    """Ephemeral registries — seed, template, local run — have no host (D-G1)."""
    assert PluginRegistry().host is None


def test_registry_carries_the_host_it_was_given() -> None:
    host = _host()
    assert PluginRegistry(host=host).host is host


# -- setting() allowlist -------------------------------------------------------


def test_setting_returns_an_allowlisted_value() -> None:
    host = _host(TAMTREE_QDRANT_URL="https://qdrant.example")
    assert host.setting("TAMTREE_QDRANT_URL") == "https://qdrant.example"


def test_setting_is_none_when_allowlisted_but_unset() -> None:
    assert _host().setting("TAMTREE_QDRANT_URL") is None


def test_setting_is_none_for_anything_off_the_allowlist() -> None:
    """A plugin must not be able to read its way to a secret."""
    host = _host(TAMTREE_ROOT_KEY="s3cret", TAMTREE_JWT_SECRET="s3cret")
    assert host.setting("TAMTREE_ROOT_KEY") is None
    assert host.setting("TAMTREE_JWT_SECRET") is None
    assert host.setting("TAMTREE_DATABASE_URL") is None
    assert host.setting("nonsense") is None


def test_allowlist_admits_no_secret_shaped_key_except_the_qdrant_api_key() -> None:
    """Guards the list against a careless future addition.

    `TAMTREE_QDRANT_API_KEY` is the one exception, and it is deliberate: the
    Qdrant adapter already reads it today, and it is what lets that adapter live
    outside `packages/server` once it is extracted.
    """
    offenders = {
        key
        for key in SETTING_ALLOWLIST
        if any(word in key for word in _SECRET_SHAPED) and key != "TAMTREE_QDRANT_API_KEY"
    }
    assert offenders == set()


def test_every_allowlisted_key_actually_exists_on_settings() -> None:
    host = _host()
    for key in SETTING_ALLOWLIST:
        assert host.setting(key) is None or isinstance(host.setting(key), str)
        assert key in {str(field.validation_alias) for field in Settings.model_fields.values()}, (
            f"{key} is allowlisted but no Settings field reads it"
        )


# -- the `database` permission (D-G3) ------------------------------------------


def _discover(monkeypatch: pytest.MonkeyPatch, *entry_points: EntryPoint) -> ServerHostServices:
    for entry_point in entry_points:
        monkeypatch.syspath_prepend(str(DATA / entry_point.name))
    host = _host()

    def provider() -> Iterable[EntryPoint]:
        return list(entry_points)

    registry = PluginRegistry(host=host)
    host.bind(registry)
    registry.discover(provider)
    return host


def test_db_is_granted_to_a_plugin_that_declares_the_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = _discover(monkeypatch, DB_EP)
    import tamtree_dbplugin  # type: ignore[import-not-found]

    assert tamtree_dbplugin.engine_seen is host._engine


def test_db_is_refused_when_the_permission_is_undeclared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _discover(monkeypatch, NODB_EP)
    import tamtree_nodbplugin  # type: ignore[import-not-found]

    refusal = tamtree_nodbplugin.refusal
    assert isinstance(refusal, PluginRefusedError)
    # The message must name both the plugin and the permission, or an operator
    # reading a boot log cannot tell what to add or where.
    assert "tamtree-nodbplugin" in str(refusal)
    assert "database" in str(refusal)


def test_db_is_refused_for_an_unattributable_caller() -> None:
    """Fail-closed: `db()` can bypass FORCE RLS, so "who is asking?" must have
    an answer before the handle is handed over."""
    host = _host()
    host.bind(PluginRegistry(host=host))
    with pytest.raises(PluginRefusedError, match="not a discovered plugin"):
        host.check_database_permission("some_random_package.module")


def test_db_is_refused_to_core_server_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """No first-party exemption: `tamtree-server` does not declare `database`,
    and core holds the engine directly rather than going through the host."""
    host = _discover(monkeypatch, DB_EP)
    with pytest.raises(PluginRefusedError, match="database"):
        host.check_database_permission("tamtree_server.knowledge_ingest")


def test_plugin_for_module_maps_a_submodule_to_its_plugin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = _discover(monkeypatch, DB_EP)
    registry = host._registry
    assert registry is not None
    loaded = registry.plugin_for_module("tamtree_dbplugin.deeply.nested")
    assert loaded is not None
    assert loaded.manifest.name == "tamtree-dbplugin"
    assert registry.plugin_for_module("unrelated") is None
