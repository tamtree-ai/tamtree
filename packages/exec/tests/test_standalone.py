"""`tamtree_exec` stands alone (D17, import-linter Rule 9).

The App Runtime agent installs this package and nothing else of ours, into an
image that runs tenant code. So it declares no dependencies, and importing it
loads nothing but the standard library. Rule 9 checks the Tamtree half of that
before any test runs; these check the rest, which a linter cannot see: the
declared dependencies, and what an import actually loads.
"""

import subprocess
import sys
import tomllib
import types
from pathlib import Path

import tamtree_exec

PACKAGE_ROOT = Path(__file__).resolve().parents[1]

# Every module in the package, including the shim the sandbox runs by path.
MODULES = sorted(
    f"tamtree_exec.{path.stem}"
    for path in (PACKAGE_ROOT / "tamtree_exec").glob("*.py")
    if path.stem != "__init__"
)


def test_the_distribution_declares_no_dependencies() -> None:
    project = tomllib.loads((PACKAGE_ROOT / "pyproject.toml").read_text())["project"]
    assert project["dependencies"] == []
    assert "optional-dependencies" not in project


def test_the_module_list_is_the_one_the_package_ships() -> None:
    # A guard on the guard: if the glob ever found nothing, the import test
    # below would pass by importing only the empty `__init__`.
    assert set(MODULES) == {
        "tamtree_exec._sandbox_shim",
        "tamtree_exec.app_calling",
        "tamtree_exec.code_execution",
        "tamtree_exec.code_run_policy",
        "tamtree_exec.sandbox",
    }


def test_importing_every_module_loads_only_the_standard_library() -> None:
    # `-S`: no site-packages at all, so a third-party import fails outright
    # rather than succeeding from this venv. `-I` would also drop the path
    # insertion below, so isolation is by `-S` plus a cleared environment.
    probe = (
        "import sys\n"
        f"sys.path.insert(0, {str(PACKAGE_ROOT)!r})\n"
        f"for name in {MODULES!r}: __import__(name)\n"
        "roots = {m.split('.')[0] for m in sys.modules}\n"
        "foreign = sorted(r for r in roots\n"
        "    if r != 'tamtree_exec' and r not in sys.stdlib_module_names\n"
        "    and r not in sys.builtin_module_names and r != '__main__')\n"
        "print(','.join(foreign))\n"
    )
    result = subprocess.run(
        [sys.executable, "-S", "-c", probe],
        capture_output=True,
        text=True,
        env={},
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "", f"non-stdlib modules loaded: {result.stdout.strip()}"


def test_the_package_re_exports_nothing() -> None:
    # One path to each name. A re-export here would be a second place to
    # import from, and the old `tamtree_sdk` paths are gone for the same reason.
    # Submodules are skipped: importing `tamtree_exec.sandbox` anywhere in the
    # process sets `sandbox` on the package, which is Python, not a re-export.
    public = [
        name
        for name, value in vars(tamtree_exec).items()
        if not name.startswith("_") and not isinstance(value, types.ModuleType)
    ]
    assert public == []
