"""P11.3 the fastembed provider: registration, the declared width, and the
absent-extra path.

⚠️ **Named `test_fastembed_plugin.py`, not `test_register.py`.** Every plugin
under `plugins/` is on mypy's `files` list with no per-plugin package root, so a
second `tests/test_register.py` is a duplicate module name and mypy refuses the
whole run. The Qdrant plugin got there first; anything after it needs a distinct
test filename.

**Nothing here runs the model.** The first `embed()` downloads ~130 MB, which is
not a thing a gate should do on every push — so the conformance suite, which does
call `embed`, is marked `local_model` and gated on `TAMTREE_LOCAL_MODEL=1`. What
runs everywhere is everything that can be checked without it: that the plugin
registers itself under the right family and name, that it declares a width the
pgvector index actually has, that it reads its cache directory from its own
declared setting, and that a default install with no `fastembed` registers
nothing at all.
"""

import os
import sys
from typing import Any

import pytest
from tamtree_embeddings_fastembed import (
    CACHE_SETTING,
    DEFAULT_DIM,
    FastEmbedProvider,
    register,
)
from tamtree_plugin_sdk.extension_manifest import extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_EMBEDDING_PROVIDERS
from tamtree_plugin_sdk.testing.contracts import EmbeddingProviderContract
from tamtree_sdk import PluginRegistry


class _Host:
    """Just enough `HostServices` to answer a setting lookup."""

    def __init__(self, settings: dict[str, str] | None = None) -> None:
        self._settings = settings or {}
        self.asked: list[str] = []

    def setting(self, key: str) -> str | None:
        self.asked.append(key)
        return self._settings.get(key)


def test_registers_under_the_embedding_provider_family() -> None:
    registry = PluginRegistry()
    register(registry)
    providers = registry.embedding_providers()
    assert "fastembed" in providers
    assert providers["fastembed"].dim == DEFAULT_DIM


def test_registers_without_a_host() -> None:
    """Unlike the Qdrant adapter, this needs no host: there is no endpoint and
    no credential, so an ephemeral registry (`seed`, template validation, local
    `run`) can hold a working provider."""
    registry = PluginRegistry()
    assert registry.host is None
    register(registry)
    assert "fastembed" in registry.embedding_providers()


def test_reads_its_cache_directory_from_its_own_declared_setting(tmp_path: Any) -> None:
    # DP-H H3: resolved from the process environment under this plugin's
    # namespace, never from core's `Settings`. The key carries `TAMTREE_` twice
    # because `plugin_settings_prefix` derives it from the distribution name —
    # `11-phase-11.md` guessed a shorter one, and a non-namespaced key is
    # refused at boot.
    assert CACHE_SETTING.startswith("TAMTREE_PLUGIN_")
    host = _Host({CACHE_SETTING: str(tmp_path)})
    registry = PluginRegistry(host=host)  # type: ignore[arg-type]
    register(registry)
    assert CACHE_SETTING in host.asked
    # Narrowed to the concrete class: the family accessor is typed to the
    # Protocol, which deliberately declares nothing about how a provider is
    # configured.
    provider = registry.embedding_providers()["fastembed"]
    assert isinstance(provider, FastEmbedProvider)
    assert provider._cache_dir == str(tmp_path)


def test_registers_nothing_when_the_extra_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """A default install boots with the declarative tier alone. An ImportError
    at boot would be a worse failure than an absent provider — and absence is
    already the honest signal, because the inventory is what the embedding
    picker renders from."""
    monkeypatch.setitem(sys.modules, "fastembed", None)
    registry = PluginRegistry()
    register(registry)
    assert "fastembed" not in registry.embedding_providers()


def test_the_manifest_is_what_puts_it_in_the_picker() -> None:
    # Read reflectively: no family Protocol declares `manifest`, because
    # `runtime_checkable` would make it mandatory.
    manifest = extension_manifest_of(FastEmbedProvider)
    assert manifest is not None
    assert manifest.tier == "code"
    # `group_label` is what sections it in the P5.1 dropdown with no frontend
    # change, and the badge is the one fact that would make someone choose this.
    assert manifest.group_label == "Built-in"
    assert any("in-process" in badge for badge in manifest.badges)
    # BC5: no vendor name in the display string a user reads.
    assert "fastembed" in manifest.display_name.lower()


def test_the_declared_width_is_one_pgvector_indexes() -> None:
    """`dim` is a ClassVar precisely because the pgvector partial HNSW indexes
    are per-width: a provider whose width is outside the set would silently turn
    every search into an exact scan."""
    assert DEFAULT_DIM in {8, 384, 512, 768, 1024, 1536, 3072}


def test_it_is_registered_under_the_right_group_constant() -> None:
    # Through the group constant rather than the accessor, so a rename of either
    # is caught here rather than at a worker's boot.
    registry = PluginRegistry()
    register(registry)
    assert "fastembed" in registry.families(GROUP_EMBEDDING_PROVIDERS)


@pytest.mark.local_model
@pytest.mark.skipif(
    os.environ.get("TAMTREE_LOCAL_MODEL") != "1",
    reason="downloads ~130 MB on first run; set TAMTREE_LOCAL_MODEL=1 to run it",
)
class TestFastEmbedContract(EmbeddingProviderContract):
    """The SDK's conformance suite against the real model.

    This is the test that proves `dim` is not a lie — everything else here takes
    the provider's word for its width, and only running it can tell.
    """

    def make_provider(self) -> FastEmbedProvider:
        return FastEmbedProvider()
