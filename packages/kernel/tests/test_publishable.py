"""One decision, two files that have to agree about it.

`make wheels` builds what `PUBLIC_PACKAGES` names; `scripts/check_publish.py`
refuses anything not in `PUBLISHABLE`. If those two lists ever disagree, the
gate is either blocking a package we meant to publish or waving through one we
did not — and the second is the one with no undo. So they are checked against
each other here, where the suite runs, rather than trusted to stay in step.
"""

import importlib.util
import re
import sys
import tomllib
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

_ROOT = Path(__file__).resolve().parents[3]


def _gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "_check_publish", _ROOT / "scripts" / "check_publish.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # `dataclasses` resolves a class's module through `sys.modules`, so a module
    # exec'd out of a path without being registered there cannot define one.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    return module


def test_the_gate_reads_the_index_it_is_about_to_write_to() -> None:
    """The bug this asserts against actually happened, on the first rehearsal.

    `publish-check` took `--index-url` while `uv publish` took `--publish-url`,
    so `make publish-wheels PUBLISH_URL=<testpypi>` gated the upload by asking
    *PyPI* whether the version was free. It was, so the gate opened; TestPyPI
    then rejected the upload as a duplicate. Two inputs that can disagree about
    one thing.
    """
    gate = _gate()
    assert gate.json_api_for("https://test.pypi.org/legacy/") == "https://test.pypi.org/pypi"
    assert gate.json_api_for("https://upload.pypi.org/legacy/") == "https://pypi.org/pypi"
    # An index nobody taught it about is refused, not guessed at: silently
    # falling back to PyPI is how the original bug read.
    assert gate.json_api_for("https://packages.example.com/simple/") is None


def test_a_publish_url_it_cannot_read_closes_the_gate() -> None:
    gate = _gate()
    result = gate.check_not_already_published("https://packages.example.com/simple/")
    assert not result.ok
    assert "no JSON API is known" in result.detail


def _gate_list() -> tuple[str, ...]:
    publishable = _gate().PUBLISHABLE
    assert isinstance(publishable, tuple)
    return publishable


def _makefile_list() -> tuple[str, ...]:
    found = re.search(
        r"^PUBLIC_PACKAGES\s*=\s*(.+)$", (_ROOT / "Makefile").read_text(encoding="utf-8"), re.M
    )
    assert found is not None, "the Makefile no longer declares PUBLIC_PACKAGES"
    return tuple(found.group(1).split())


def test_the_makefile_builds_exactly_what_the_gate_allows() -> None:
    assert _makefile_list() == _gate_list()


def test_these_packages_are_the_ones_that_publish() -> None:
    # Not a tautology: it is the assertion that catches a package being added to
    # both lists at once, which is the shape the review would miss.
    assert _gate_list() == ("tamtree-plugin-sdk", "tamtree-exec")


def test_the_kernel_can_never_be_published() -> None:
    """D17: kernel code is never published. Two locks, because a list is one
    edit away from changing: the gate does not name it, and its own metadata
    carries the classifier PyPI refuses outright."""
    assert "tamtree-kernel" not in _gate_list()
    kernel = tomllib.loads((_ROOT / "packages/kernel/pyproject.toml").read_text(encoding="utf-8"))
    assert "Private :: Do Not Upload" in kernel["project"]["classifiers"]


def test_a_working_tree_version_closes_the_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = _gate()
    monkeypatch.setattr(gate, "version_of", lambda name: "0.1.0.dev0")
    assert not gate.check_versions_are_releases().ok
    monkeypatch.setattr(gate, "version_of", lambda name: "0.1.0")
    assert gate.check_versions_are_releases().ok


def _wheel(tmp_path: Path, name: str, entries: list[str]) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir(exist_ok=True)
    with zipfile.ZipFile(dist / f"{name}-2.0.0-py3-none-any.whl", "w") as archive:
        for entry in entries:
            archive.writestr(entry, "")
    return dist


def test_a_kernel_module_inside_a_public_wheel_closes_the_gate(tmp_path: Path) -> None:
    """D17 T4.2: the list of *distributions* is not enough — a bad `packages`
    glob can put kernel code inside a wheel whose name is on the list."""
    dist = _wheel(
        tmp_path,
        "tamtree_plugin_sdk",
        [
            "tamtree_plugin_sdk/__init__.py",
            "tamtree_kernel/registry.py",
            "tamtree_plugin_sdk-2.0.0.dist-info/METADATA",
        ],
    )
    result = _gate().check_wheel_contents(dist)
    assert not result.ok
    assert "tamtree_kernel" in result.detail


def test_a_wheel_holding_only_its_own_package_passes(tmp_path: Path) -> None:
    dist = _wheel(
        tmp_path,
        "tamtree_exec",
        ["tamtree_exec/__init__.py", "tamtree_exec-2.0.0.dist-info/METADATA"],
    )
    assert _gate().check_wheel_contents(dist).ok
