"""Rule 8, where import-linter cannot look (D17 P4).

Every plugin in this repo — `plugins/*`, `examples/plugins/*` and the plugin half
of each `examples/packages/*` bundle — imports `tamtree_plugin_sdk` and its own
package, and no other Tamtree package. Import-linter enforces that for the
`plugins/*` installed in the workspace; the examples are standalone projects it
never imports, so this reads their source instead, tests included: an example is
what a third-party author copies, and a kernel import there is one they copy too.
"""

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
CONSUMERS = sorted(
    [
        *(REPO_ROOT / "plugins").glob("*/pyproject.toml"),
        *(REPO_ROOT / "examples" / "plugins").glob("*/pyproject.toml"),
        *(REPO_ROOT / "examples" / "packages").glob("*/plugin/pyproject.toml"),
    ]
)


def _own_packages(root: Path) -> set[str]:
    """The import packages a distribution ships: every directory under it with
    an `__init__.py` whose parent has none (flat or `src/` layout)."""
    return {
        init.parent.name
        for init in root.rglob("__init__.py")
        if not (init.parent.parent / "__init__.py").exists()
    }


def _tamtree_imports(path: Path) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return {root for root in roots if root.startswith("tamtree")}


def test_there_are_consumers_to_check() -> None:
    assert len(CONSUMERS) >= 5, [str(p) for p in CONSUMERS]


@pytest.mark.parametrize(
    "pyproject", CONSUMERS, ids=[str(p.parent.relative_to(REPO_ROOT)) for p in CONSUMERS]
)
def test_a_plugin_imports_only_the_plugin_sdk(pyproject: Path) -> None:
    root = pyproject.parent
    allowed = {"tamtree_plugin_sdk", *_own_packages(root)}
    offenders = {
        str(path.relative_to(REPO_ROOT)): sorted(_tamtree_imports(path) - allowed)
        for path in root.rglob("*.py")
        if ".venv" not in path.parts
    }
    assert {f: bad for f, bad in offenders.items() if bad} == {}
