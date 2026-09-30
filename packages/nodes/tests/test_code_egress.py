"""T2.3/T2.4 acceptance: the deployment-profile gate and the D-CN8 egress model.

The escape attempts themselves are the ST-x suite (T2.5); this file covers the
level resolution, the migration off the old boolean, and that each level reaches
the runtime as the right thing.
"""

import ipaddress
import os
import shutil
from typing import Any

import pytest
from tamtree_exec.code_execution import PY_IP_BLOCKED
from tamtree_nodes import CodeNode
from tamtree_nodes.code import build_hosts, resolve_network_level
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, ToolLimits
from tamtree_plugin_sdk.http_client import _ip_blocked

needs_deno = pytest.mark.skipif(
    shutil.which("deno") is None and not os.environ.get("TAMTREE_DENO_BIN"),
    reason="Deno is not installed on this machine",
)


def _ctx(code: str, *, language: str = "python", **params: object) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {}})]},
        params={"language": language, "code": code, **params},
    )


# --- deployment-profile gate (TI-4, T2.3) ---------------------------------


async def test_hosted_profile_refuses_to_run_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    with pytest.raises(RuntimeError, match="Code steps are turned off on this deployment"):
        await CodeNode().execute(_ctx("items = []"))


@needs_deno
async def test_hosted_profile_refuses_javascript_too(monkeypatch: pytest.MonkeyPatch) -> None:
    # The gate sits before language dispatch, so a new language can never
    # accidentally arrive without it.
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    with pytest.raises(RuntimeError, match="Code steps are turned off on this deployment"):
        await CodeNode().execute(_ctx("items = [];", language="javascript"))


async def test_self_host_profile_is_unaffected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "self_host")
    outputs = await CodeNode().execute(_ctx("items = [{'json': {'ok': True}}]"))
    assert [item.json_ for item in outputs["main"]] == [{"ok": True}]


async def test_unset_profile_defaults_to_self_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAMTREE_DEPLOYMENT_PROFILE", raising=False)
    outputs = await CodeNode().execute(_ctx("items = [{'json': {'ok': True}}]"))
    assert [item.json_ for item in outputs["main"]] == [{"ok": True}]


# --- level resolution + migration (D-CN8, T2.4) ---------------------------


@pytest.mark.parametrize("level", ["off", "allowlist", "full"])
def test_explicit_levels_pass_through(level: str) -> None:
    assert resolve_network_level(level) == level


def test_the_old_boolean_migrates_true_to_full() -> None:
    # Pre-T2.4 flows only said yes/no, and yes meant "reach anything".
    assert resolve_network_level(None, True) == "full"
    assert resolve_network_level(None, False) == "off"


def test_an_explicit_level_wins_over_the_legacy_boolean() -> None:
    assert resolve_network_level("allowlist", True) == "allowlist"


def test_unknown_level_is_refused_rather_than_defaulted() -> None:
    # Defaulting an unrecognised value would silently pick a security posture.
    with pytest.raises(ValueError, match="unknown internet access setting"):
        resolve_network_level("sometimes")


def test_hosts_accept_both_row_shapes_and_are_normalised() -> None:
    rows = [
        {"key": "", "value": "API.Example.com"},
        "https://cdn.example.com/path",
        {"value": "api.example.com"},  # duplicate after normalising
        {"value": ""},
    ]
    assert build_hosts(rows) == ["api.example.com", "cdn.example.com"]


def test_empty_hosts_are_fine() -> None:
    assert build_hosts(None) == []
    assert build_hosts([]) == []


# --- enforcement ----------------------------------------------------------


async def test_python_off_denies_any_connection() -> None:
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(_ctx(code, network="off"))


async def test_python_allowlist_denies_a_host_not_on_the_list() -> None:
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError, match="may only reach"):
        await CodeNode().execute(
            _ctx(code, network="allowlist", network_hosts=[{"value": "api.example.com"}])
        )


async def test_python_allowlist_permits_a_listed_host() -> None:
    # Port 9 is discard; nothing listens, so a permitted attempt fails at the
    # socket layer (or times out offline) rather than with the sandbox's
    # refusal. A public address: listing a private one does not unlock it (H2).
    code = "import socket\nsocket.create_connection(('1.1.1.1', 9), timeout=1)"
    with pytest.raises(RuntimeError) as excinfo:
        await CodeNode().execute(
            _ctx(code, network="allowlist", network_hosts=[{"value": "1.1.1.1"}])
        )
    assert "may only reach" not in str(excinfo.value)
    assert "network access is disabled" not in str(excinfo.value)
    assert "private or internal" not in str(excinfo.value)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "224.0.0.1",
        "240.0.0.1",
        "8.8.8.8",
        "1.1.1.1",
        "::1",
        "fe80::1",
        "fc00::1",
        "fd00:ec2::254",
        "::ffff:127.0.0.1",
        "2606:4700::1111",
    ],
)
def test_the_launcher_blocks_exactly_what_the_sdk_blocks(address: str) -> None:
    """H2: one egress policy. The launcher restates the SDK's private-range test
    (it can import neither the SDK nor anything outside the stdlib), so the
    restatement is held to the original here."""
    namespace: dict[str, Any] = {}
    exec(PY_IP_BLOCKED, namespace)
    addr = ipaddress.ip_address(address)
    assert namespace["_ip_blocked"](addr) is _ip_blocked(addr, block_private=True)


async def test_python_cannot_listen_even_at_full() -> None:
    code = "import socket\ns = socket.socket()\ns.bind(('127.0.0.1', 0))\ns.listen(1)\nitems = []"
    with pytest.raises(RuntimeError, match="can't listen for incoming connections"):
        await CodeNode().execute(_ctx(code, network="full"))


@needs_deno
async def test_javascript_allowlist_is_enforced_by_the_runtime() -> None:
    code = "await fetch('http://example.com/');"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(
            _ctx(code, language="javascript", network="allowlist", network_hosts=["api.other.com"])
        )


@needs_deno
async def test_javascript_cannot_listen_even_at_full() -> None:
    code = "Deno.listen({ port: 0 });\nitems = [];"
    with pytest.raises(RuntimeError, match="can't listen for incoming connections"):
        await CodeNode().execute(_ctx(code, language="javascript", network="full"))


def test_tool_limits_allow_network_is_a_view_of_the_level() -> None:
    assert ToolLimits(network="off").allow_network is False
    assert ToolLimits(network="allowlist").allow_network is True
    assert ToolLimits(network="full").allow_network is True
