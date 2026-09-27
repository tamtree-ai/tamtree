"""G10 — a refused registration names the member that is missing.

Before this, the boot error said which *protocol* was not satisfied and stopped
there, which is the one fact the author already knows. mypy emits the member name
(`missing following "KnowledgeSource" protocol member: fetch`); the registry had
the same information and threw it away.

`isinstance` checks presence only, so a wrongly-shaped method still passes boot
and fails at use — that is what the scaffolded contract-test subclass catches,
and it is deliberately out of scope here.
"""

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_kernel.hooks import AuditSink
from tamtree_kernel.registry import _missing_members
from tamtree_plugin_sdk.groups import GROUP_KNOWLEDGE_SOURCES


class _NoFetch:
    """Declares `kind` and nothing else — the common half-finished stub."""

    kind = "acme"


class _Nothing:
    """Neither member."""


class _NotASink:
    """`AuditSink` wants `record`; this has the wrong verb."""

    async def send(self, entry: object) -> None: ...


def _register(implementation: object) -> str:
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError) as excinfo:
        registry.register(GROUP_KNOWLEDGE_SOURCES, "acme", implementation, plugin="acme-ext")
    return str(excinfo.value)


def test_a_family_refusal_names_the_missing_member() -> None:
    message = _register(_NoFetch())
    assert "KnowledgeSource" in message
    assert "missing: fetch" in message


def test_two_missing_members_are_both_named_sorted() -> None:
    message = _register(_Nothing())
    assert "missing: fetch, kind" in message


def test_a_hook_refusal_names_the_missing_member() -> None:
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError) as excinfo:
        registry.register_hook("audit_sink", _NotASink())
    message = str(excinfo.value)
    assert "AuditSink" in message
    assert "missing: record" in message


def test_the_empty_diff_says_so_rather_than_printing_an_empty_list() -> None:
    """`isinstance` can fail with every member present — a member shadowed by a
    falsy class attribute does it. Saying "missing: " there would imply nothing
    is wrong, which is worse than the old message."""

    class _ShadowedFetch:
        kind = "acme"
        fetch = None  # present as an attribute, so `hasattr` is True

    message = _register(_ShadowedFetch())
    assert "missing:" not in message
    assert "every declared member is present" in message


def test_a_protocol_without_protocol_attrs_degrades_to_the_plain_message() -> None:
    """`__protocol_attrs__` is a CPython 3.12 implementation detail, not public
    `typing` API. A future rename must degrade the error, never break the boot.

    Exercised on the helper rather than through `register`: `runtime_checkable`
    isinstance *reads* that same attribute, so removing it from a live protocol
    would make the check pass and there would be no refusal to inspect."""

    class _NoAttrs:
        """Stands in for a CPython that has renamed the internal."""

    assert _missing_members(_NoAttrs, object()) == ""


def test_a_conforming_implementation_still_registers() -> None:
    """The diff is computed inside the refusal branch, so the success path is
    untouched — asserted rather than reasoned about."""

    class _Good:
        kind = "acme"
        name = "acme"

        async def fetch(self, config: dict[str, object], ctx: object) -> object: ...

    registry = PluginRegistry()
    registry.register(GROUP_KNOWLEDGE_SOURCES, "acme", _Good(), plugin="acme-ext")
    assert "acme" in registry.families(GROUP_KNOWLEDGE_SOURCES)


def test_audit_sink_protocol_declares_record() -> None:
    """Guards the fixture above: if `AuditSink` ever renames its member, this
    fails here rather than making the diagnostic test silently vacuous."""
    assert "record" in AuditSink.__protocol_attrs__  # type: ignore[attr-defined]
