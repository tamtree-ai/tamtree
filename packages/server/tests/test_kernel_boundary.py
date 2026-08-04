"""§20.1: nothing on the API's import path may import a plugin package.

`make kernel-smoke` already proves this — it boots the API in an environment
where the plugin packages are not installed, so a module-level
`from tamtree_nodes import ...` anywhere `create_app` reaches fails the boot
outright. But that gate builds its own venv and runs nowhere else, so a break
in it survives until someone runs it: three separate commits added a
module-level plugin import to `tamtree_server` before one was noticed.

This is the same claim, checked statically and in the ordinary test run. It
reads imports rather than executing them, so it needs no second environment and
costs milliseconds.

Three shapes are sanctioned and deliberately invisible here (§20.2 rule 4
permits the server→plugin dependency; §20.1 forbids only *paying* for it at
boot): an import inside a function, one under `TYPE_CHECKING`, and one inside a
`try/except ModuleNotFoundError` — the last being how `app.py` mounts the
optional AI and evals surfaces, present on a full install and absent on a
kernel one. Anything else on the path is a boot the kernel cannot survive.
"""

import ast
from importlib.metadata import entry_points
from pathlib import Path

import pytest
import tamtree_server

PLUGIN_PACKAGES = (
    "tamtree_nodes",
    "tamtree_ai",
    "tamtree_guardrails",
    "tamtree_evals",
    "tamtree_runner",
)

_ROOT = Path(tamtree_server.__file__).parent


def _import_time_imports(tree: ast.Module) -> list[tuple[str, int]]:
    """Every module this file *requires* at import, with its line.

    Function bodies are skipped (that is what makes a deferred import
    deferred); class bodies are not, because they run at import. A
    `TYPE_CHECKING` block is skipped for the same reason as a function body —
    it never executes. The body of a `try` that catches `ModuleNotFoundError`
    is skipped because it is allowed to fail: the module is optional by
    construction, and that is the shape `app.py` uses for the plugin-backed
    routers.
    """
    found: list[tuple[str, int]] = []

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if isinstance(child, ast.If) and _is_type_checking(child.test):
                for orelse in child.orelse:
                    visit(orelse)
                continue
            if isinstance(child, ast.Try) and _catches_missing_module(child):
                continue
            if isinstance(child, ast.ImportFrom) and child.module and child.level == 0:
                found.append((child.module, child.lineno))
            elif isinstance(child, ast.Import):
                found.extend((alias.name, child.lineno) for alias in child.names)
            visit(child)

    def _is_type_checking(test: ast.expr) -> bool:
        if isinstance(test, ast.Name):
            return test.id == "TYPE_CHECKING"
        return isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"

    def _catches_missing_module(node: ast.Try) -> bool:
        names = {"ImportError", "ModuleNotFoundError"}
        for handler in node.handlers:
            caught = handler.type
            if isinstance(caught, ast.Name) and caught.id in names:
                return True
            if isinstance(caught, ast.Tuple) and any(
                isinstance(elt, ast.Name) and elt.id in names for elt in caught.elts
            ):
                return True
        return False

    visit(tree)
    return found


def _entry_point_modules() -> set[str]:
    """The server's own `tamtree.plugins` targets — discovery imports each one
    during `create_app`'s lifespan, so they are on the boot path too even
    though no module imports them."""
    modules = set()
    for entry_point in entry_points(group="tamtree.plugins"):
        module = entry_point.value.split(":", 1)[0]
        if module.startswith("tamtree_server."):
            modules.add(module.removeprefix("tamtree_server."))
    return modules


def _boot_path_modules() -> set[str]:
    """`app` and everything it (transitively) imports at import time."""
    seen: set[str] = set()
    pending = ["app", *_entry_point_modules()]
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        path = _ROOT / (name.replace(".", "/") + ".py")
        if not path.exists():
            continue
        for module, _ in _import_time_imports(ast.parse(path.read_text())):
            if module.startswith("tamtree_server."):
                pending.append(module.removeprefix("tamtree_server."))
    return seen


def test_entry_points_are_on_the_boot_path() -> None:
    """Guards the guard: if the server stops registering entry points under
    its own name, the sweep below silently narrows instead of failing."""
    assert _entry_point_modules(), "no tamtree_server entry points found to check"


@pytest.mark.parametrize("module_name", sorted(_boot_path_modules()))
def test_no_plugin_import_at_boot(module_name: str) -> None:
    path = _ROOT / (module_name.replace(".", "/") + ".py")
    if not path.exists():  # a package, or a module that moved
        return
    offenders = [
        f"{module_name}.py:{line} imports {module}"
        for module, line in _import_time_imports(ast.parse(path.read_text()))
        if module.split(".", 1)[0] in PLUGIN_PACKAGES
    ]
    assert not offenders, (
        "§20.1: these run when the API boots, and the kernel boots with no "
        "plugin packages installed — move the import inside the function that "
        "needs it, or move what it needs into the SDK:\n  " + "\n  ".join(offenders)
    )
