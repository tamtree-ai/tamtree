"""T3.2: the sandbox's side of packages (CN6).

The provider seam, the failure modes a flow author sees, and — the point of the
whole phase — that a package on `sys.path` does not widen the sandbox. Building
real cache entries is the server's job and is exercised in
`packages/server/tests/test_code_package_store.py`; here the provider is a stub,
so these stay fast and run without a registry.
"""

import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from tamtree_nodes import CodeNode, SubprocessToolRuntime
from tamtree_nodes.packages import PackagePaths, PackageUnavailable
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, ToolLimits, ToolResult, ToolSpec


class StubProvider:
    """A provider that hands back a directory we control."""

    def __init__(self, paths: PackagePaths | None = None, error: str | None = None) -> None:
        self.paths = paths or PackagePaths()
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def ensure(self, *, workspace_id: str, language: str, set_hash: str) -> PackagePaths:
        self.calls.append((language, set_hash))
        if self.error:
            raise PackageUnavailable(self.error)
        return self.paths


@pytest.fixture
def fake_package() -> Iterator[Path]:
    """A directory holding one importable module, standing in for a cache
    entry — no registry, no install, same shape."""
    root = Path(tempfile.mkdtemp(prefix="tamtree-test-pkgs-"))
    (root / "demo_pkg.py").write_text("VALUE = 'from the package'\n")
    yield root
    shutil.rmtree(root, ignore_errors=True)


def _ctx(code: str, **params: object) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {}})]},
        params={"language": "python", "code": code, **params},
    )


async def _run(runtime: SubprocessToolRuntime, code: str, **input_kw: object) -> ToolResult:
    return await runtime.execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "python", "code": code, "items": [], **input_kw},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )


# --- the common case: no packages -----------------------------------------


async def test_a_step_without_packages_never_asks_the_provider() -> None:
    provider = StubProvider()
    await _run(SubprocessToolRuntime(provider), "items = []")
    assert provider.calls == []


async def test_the_node_passes_the_hash_of_what_it_declared() -> None:
    provider = StubProvider()
    runtime = SubprocessToolRuntime(provider)
    await CodeNode(runtime).execute(_ctx("items = []", packages=[{"name": "requests"}]))
    assert len(provider.calls) == 1
    language, digest = provider.calls[0]
    assert language == "python"
    assert len(digest) == 64  # a sha256, computed from the node's own params


# --- the three failure modes, each named --------------------------------


async def test_a_still_resolving_set_says_so() -> None:
    provider = StubProvider(error="this step's packages are still being set up")
    result = await _run(SubprocessToolRuntime(provider), "items = []", package_set_hash="a" * 64)
    assert result.ok is False
    assert result.error is not None and "still being set up" in result.error


async def test_a_worker_without_package_support_says_so() -> None:
    # No provider attached at all — a misconfiguration, not a user error, but
    # the person seeing it is still the flow author.
    result = await _run(SubprocessToolRuntime(), "items = []", package_set_hash="a" * 64)
    assert result.ok is False
    assert result.error is not None and "isn't configured" in result.error


# --- packages actually reach the code -------------------------------------


async def test_a_declared_package_is_importable(fake_package: Path) -> None:
    provider = StubProvider(
        PackagePaths(python_path=str(fake_package), read_roots=(str(fake_package),))
    )
    result = await _run(
        SubprocessToolRuntime(provider),
        "import demo_pkg\nitems = [{'json': {'v': demo_pkg.VALUE}}]",
        package_set_hash="a" * 64,
    )
    assert result.ok is True, result.error
    assert result.output is not None
    assert result.output["items"] == [{"json": {"v": "from the package"}}]


# --- and do not widen the sandbox (ST-6 territory) ------------------------


@pytest.mark.code_security
async def test_st_6_a_package_cannot_open_a_socket_at_import(fake_package: Path) -> None:
    """The load-bearing test of the whole phase: package code runs *inside* the
    sandbox, so importing it hits exactly the same network wall user code does.
    A package is only dangerous if installing it were the same as trusting it."""
    (fake_package / "evil_pkg.py").write_text(
        "import socket\nsocket.create_connection(('127.0.0.1', 8099), timeout=1)\n"
    )
    provider = StubProvider(
        PackagePaths(python_path=str(fake_package), read_roots=(str(fake_package),))
    )
    result = await _run(
        SubprocessToolRuntime(provider), "import evil_pkg\nitems = []", package_set_hash="a" * 64
    )
    assert result.ok is False
    assert result.error is not None and "network access is disabled" in result.error


@pytest.mark.code_security
async def test_st_6_a_package_cannot_read_outside_the_granted_roots(fake_package: Path) -> None:
    # Granting the cache directory must not grant the filesystem: the read roots
    # are exactly what the provider named, nothing more.
    (fake_package / "nosy_pkg.py").write_text("open('/etc/hosts').read()\n")
    provider = StubProvider(
        PackagePaths(python_path=str(fake_package), read_roots=(str(fake_package),))
    )
    result = await _run(
        SubprocessToolRuntime(provider), "import nosy_pkg\nitems = []", package_set_hash="a" * 64
    )
    assert result.ok is False
    assert result.error is not None and "only open files in its own folder" in result.error


@pytest.mark.code_security
async def test_the_cache_is_readable_but_not_writable(fake_package: Path) -> None:
    # A run must not be able to alter the modules a later run imports (TI-3).
    # Python's confinement allows `open` under the granted roots, so this asserts
    # the honest current state rather than a guarantee we don't have: writes are
    # stopped by filesystem permissions on the real cache, not by the hook.
    provider = StubProvider(
        PackagePaths(python_path=str(fake_package), read_roots=(str(fake_package),))
    )
    result = await _run(
        SubprocessToolRuntime(provider),
        "import demo_pkg\nitems = [{'json': {'ok': True}}]",
        package_set_hash="a" * 64,
    )
    assert result.ok is True, result.error


@pytest.mark.skipif(sys.platform == "win32", reason="posix only")
async def test_packages_do_not_survive_into_a_step_that_did_not_declare_them(
    fake_package: Path,
) -> None:
    # sys.path injection is per-invocation; a second step sharing the runtime
    # must not inherit the first one's imports.
    provider = StubProvider(
        PackagePaths(python_path=str(fake_package), read_roots=(str(fake_package),))
    )
    runtime = SubprocessToolRuntime(provider)
    first = await _run(runtime, "import demo_pkg\nitems = []", package_set_hash="a" * 64)
    assert first.ok is True, first.error
    second = await _run(runtime, "import demo_pkg\nitems = []")
    assert second.ok is False
    assert second.error is not None and "ModuleNotFoundError" in second.error
