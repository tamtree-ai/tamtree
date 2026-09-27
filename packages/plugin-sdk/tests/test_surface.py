"""The plugin contract is defined once, here, and the kernel only imports it (D17 P3).

The registry checks a plugin with `isinstance` against the Protocols, so the
class a plugin implements against has to be *the* class — a second definition
anywhere (a copied Protocol, a kernel re-export that drifted into a subclass)
passes every static check and fails at boot. These tests make that structural.
"""

import importlib
import inspect
import pkgutil
from types import ModuleType

import tamtree_kernel
import tamtree_plugin_sdk
import tamtree_plugin_sdk.testing


def _modules(package: ModuleType) -> list[ModuleType]:
    found = [package]
    for info in pkgutil.walk_packages(package.__path__, prefix=f"{package.__name__}."):
        found.append(importlib.import_module(info.name))
    return found


def _public_classes(package: ModuleType) -> dict[str, list[str]]:
    """Public class name -> every module of `package` that *defines* one."""
    defined: dict[str, list[str]] = {}
    for module in _modules(package):
        for name, obj in vars(module).items():
            if (
                inspect.isclass(obj)
                and obj.__module__ == module.__name__
                and not name.startswith("_")
            ):
                defined.setdefault(name, []).append(module.__name__)
    return defined


def test_every_exported_name_is_defined_in_the_plugin_sdk() -> None:
    for namespace in (tamtree_plugin_sdk, tamtree_plugin_sdk.testing):
        for name in namespace.__all__:
            obj = getattr(namespace, name)
            home = getattr(obj, "__module__", None)
            if home is not None and (inspect.isclass(obj) or inspect.isfunction(obj)):
                assert home.split(".")[0] == "tamtree_plugin_sdk", f"{name} is defined in {home}"


def test_each_plugin_class_is_defined_exactly_once() -> None:
    twice = {n: m for n, m in _public_classes(tamtree_plugin_sdk).items() if len(m) > 1}
    assert twice == {}


def test_the_kernel_redefines_no_plugin_class() -> None:
    plugin = _public_classes(tamtree_plugin_sdk)
    kernel = _public_classes(tamtree_kernel)
    assert {n: kernel[n] for n in plugin.keys() & kernel.keys()} == {}


def test_the_kernel_reexports_none_of_the_plugin_surface() -> None:
    assert set(tamtree_kernel.__all__).isdisjoint(tamtree_plugin_sdk.__all__)


def test_the_plugin_sdk_imports_no_kernel_module() -> None:
    """Import-linter's rule for this lands in P4 (T4.1); until then, the loaded
    modules say it. Import the plugin SDK alone in a fresh interpreter."""
    import subprocess
    import sys

    probe = (
        "import sys, tamtree_plugin_sdk, tamtree_plugin_sdk.testing\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] == 'tamtree_kernel'))"
    )
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
