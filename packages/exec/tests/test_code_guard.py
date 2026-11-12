"""C1/H2: the Python launcher's audit-hook guard, one escape per event family.

The guard is defence in depth — a native extension calling the kernel directly
walks past it — but every way out it *can* see must be refused, and ordinary
code must not notice it is there. These run the real launcher through
`run_code`, so they exercise what both drivers ship.
"""

from __future__ import annotations

import pytest
from tamtree_exec.code_execution import (
    DENO_DENIED_NET,
    NO_PACKAGES,
    SCRATCH_DENO_DIR,
    ExecLimits,
    NetworkLevel,
    PackagePaths,
    run_code,
    spawn_plan,
)


async def _run(code: str, network: NetworkLevel = "off", allowlist: tuple[str, ...] = ()) -> str:
    """The step's error, or `""` when it succeeded."""
    result = await run_code(
        code=code,
        language="python",
        items=[{"json": {}}],
        limits=ExecLimits(network=network, egress_allowlist=allowlist, timeout_s=15),
    )
    return "" if result.ok else (result.error or "failed without an error")


async def test_ordinary_code_does_not_notice_the_guard() -> None:
    code = (
        "import collections, datetime, json, logging, re\n"
        "import ctypes  # importing it is fine; using it is not\n"
        "logging.getLogger('step').warning('hello')\n"
        "items = [{'json': {'ok': True}}]"
    )
    assert await _run(code) == ""


@pytest.mark.parametrize(
    "code",
    [
        pytest.param("import subprocess\nsubprocess.run(['id'])", id="subprocess"),
        pytest.param("import os\nos.system('id')", id="os.system"),
        pytest.param("import os\nos.execv('/bin/sh', ['sh'])", id="os.exec"),
        pytest.param("import os\nos.posix_spawn('/bin/sh', ['sh'], {})", id="os.posix_spawn"),
        pytest.param("import os\nos.fork()", id="os.fork"),
        pytest.param("import pty\npty.spawn('/bin/sh')", id="pty"),
        pytest.param("import os\nos.kill(1, 0)", id="os.kill"),
    ],
)
async def test_starting_or_signalling_a_process_is_refused(code: str) -> None:
    assert "can't start other programs" in await _run(code)


async def test_the_unaudited_fork_primitive_is_unreachable() -> None:
    """`subprocess.Popen` is audited; the `_posixsubprocess.fork_exec` under it
    is not. It is replaced before the hook goes in, and a fresh load refused."""
    direct = "import _posixsubprocess\n_posixsubprocess.fork_exec()"
    assert "can't start other programs" in await _run(direct)
    reloaded = "import sys\ndel sys.modules['_posixsubprocess']\nimport _posixsubprocess"
    assert "can't start other programs" in await _run(reloaded)


@pytest.mark.parametrize(
    "code",
    [
        pytest.param("import ctypes\nctypes.CDLL(None).system(b'id')", id="dlsym"),
        pytest.param("import ctypes\nctypes.CDLL('libc.so.6')", id="dlopen"),
        pytest.param("import ctypes\nctypes.c_int.from_address(0)", id="cdata"),
    ],
)
async def test_native_code_through_ctypes_is_refused(code: str) -> None:
    assert "run native code" in await _run(code)


async def test_another_processes_environment_is_unreadable() -> None:
    """The worker's environment holds the DB URL and the master key."""
    assert "only open files in its own folder" in await _run("open('/proc/1/environ').read()")


async def test_the_guard_cannot_be_switched_off_from_main() -> None:
    """The launcher runs as `__main__`; its config is captured, not global."""
    code = (
        "import __main__\n"
        "__main__._network = 'full'\n"
        "import socket\n"
        "socket.create_connection(('203.0.113.1', 9), timeout=1)"
    )
    assert "network access is disabled" in await _run(code)


async def test_the_hook_cannot_be_found_through_gc() -> None:
    assert "interpreter's internals" in await _run("import gc\ngc.get_objects()")


@pytest.mark.parametrize("network", ["full", "allowlist"])
@pytest.mark.parametrize("host", ["169.254.169.254", "127.0.0.1", "10.0.0.1", "::1"])
async def test_private_and_metadata_addresses_are_refused_at_every_level(
    network: NetworkLevel, host: str
) -> None:
    """H2, including an allowlist that names the address outright."""
    code = f"import socket\nsocket.create_connection(({host!r}, 80), timeout=1)"
    error = await _run(code, network=network, allowlist=(host,))
    assert "private or internal network addresses" in error


async def test_a_name_that_resolves_to_loopback_is_refused() -> None:
    code = "import socket\nsocket.create_connection(('localhost', 9), timeout=1)"
    assert "private or internal network addresses" in await _run(code, network="full")


@pytest.mark.parametrize("network", ["full", "allowlist"])
async def test_a_name_handed_to_connect_itself_is_refused(network: NetworkLevel) -> None:
    """B1 phase 2: `connect` resolves a name inside the C call, after the hook
    has checked it, so a rebinding answer would reach a private address."""
    code = "import socket\ns = socket.socket()\ns.connect(('example.com', 80))"
    error = await _run(code, network=network, allowlist=("example.com",))
    assert "connect to addresses, not names" in error


async def test_a_unix_socket_is_not_an_internet_host() -> None:
    code = "import socket\ns = socket.socket(socket.AF_UNIX)\ns.connect('/var/run/docker.sock')"
    assert "only connect to internet hosts" in await _run(code, network="full")


async def test_a_public_address_is_still_reachable_at_full() -> None:
    """Nothing listens on the discard port; the attempt fails at the socket
    layer (or times out offline), never with the guard's refusal."""
    code = (
        "import socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 9), timeout=1)\n"
        "except OSError:\n"
        "    pass\n"
        "items = []"
    )
    assert await _run(code, network="full") == ""


async def test_an_unlisted_name_is_refused_before_it_resolves() -> None:
    code = "import socket\nsocket.getaddrinfo('example.com', 80)"
    error = await _run(code, network="allowlist", allowlist=("api.other.com",))
    assert "may only reach: api.other.com" in error


@pytest.mark.parametrize("network", ["full", "allowlist"])
def test_javascript_denies_metadata_and_loopback_whenever_it_has_network(
    network: NetworkLevel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_DENO_BIN", "/bin/true")  # argv only; nothing runs
    limits = ExecLimits(network=network, egress_allowlist=("169.254.169.254",))
    argv = spawn_plan("javascript", limits, NO_PACKAGES).argv("/tmp/step")
    assert "--deny-net=" + ",".join(DENO_DENIED_NET) in argv


def test_javascript_with_network_off_needs_no_deny(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DENO_BIN", "/bin/true")
    argv = spawn_plan("javascript", ExecLimits(network="off"), NO_PACKAGES).argv("/tmp/step")
    assert not any(arg.startswith(("--allow-net", "--deny-net")) for arg in argv)


def test_javascript_always_gets_a_deno_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    """A pooled uid has no home, so Deno falls back to nothing and will not start.

    With no package set the run gets a cache dir in its own workdir (relative:
    Deno resolves it against the cwd); with one, the package cache.
    """
    monkeypatch.setenv("TAMTREE_DENO_BIN", "/bin/true")
    limits = ExecLimits(network="off")
    assert spawn_plan("javascript", limits, NO_PACKAGES).extra_env == {"DENO_DIR": SCRATCH_DENO_DIR}
    assert not SCRATCH_DENO_DIR.startswith("/")
    cached = PackagePaths(deno_dir="/cache/js", read_roots=("/cache/js",))
    assert spawn_plan("javascript", limits, cached).extra_env == {"DENO_DIR": "/cache/js"}
