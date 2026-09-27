"""G10 — the `plugins/` home stays wired into the repo gates.

`plugins/*` are first-party optional integrations that live outside `packages/`
so import-linter Rule 7 can forbid the core from reaching them. Every guarantee
in `plugins/README.md` is a line in the root `pyproject.toml`, and every one of
those lines is added by hand — import-linter's wildcards match whole module-name
components, so a plugin cannot be covered by pattern.

That makes a forgotten entry the failure mode worth testing: a plugin missing
from Rule 7 is not protected, one missing from `[tool.uv.workspace]` is not
linted or type-checked, and neither omission announces itself. These tests turn
both into a CI failure.
"""

import tomllib
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PLUGINS_DIR = REPO_ROOT / "plugins"
ROOT_PYPROJECT = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())

_CORE_SOURCE_MODULES = {
    "tamtree_kernel",
    "tamtree_engine",
    "tamtree_server",
    "tamtree_ai",
    "tamtree_guardrails",
    "tamtree_evals",
    "tamtree_nodes",
    "tamtree_runner",
}


def _rule(number: int) -> dict[str, Any]:
    contracts = ROOT_PYPROJECT["tool"]["importlinter"]["contracts"]
    matches = [c for c in contracts if str(c["name"]).startswith(f"Rule {number}:")]
    assert len(matches) == 1, f"Rule {number} must exist exactly once"
    return dict(matches[0])


def _rule_7() -> dict[str, Any]:
    return _rule(7)


def _distributions() -> list[Path]:
    """Every `plugins/<dist>/` that carries a pyproject — the README's shape."""
    if not PLUGINS_DIR.is_dir():
        return []
    return sorted(p for p in PLUGINS_DIR.iterdir() if (p / "pyproject.toml").is_file())


def _module_names(distribution: Path) -> list[str]:
    """The import package(s) a distribution ships, from its wheel target."""
    data = tomllib.loads((distribution / "pyproject.toml").read_text())
    wheel = data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {}).get("wheel")
    assert wheel is not None, (
        f"{distribution.name} must declare [tool.hatch.build.targets.wheel] packages "
        "so its import package name is discoverable"
    )
    return [Path(p).name for p in wheel["packages"]]


def _all_plugin_modules() -> list[tuple[str, str]]:
    return [(d.name, module) for d in _distributions() for module in _module_names(d)]


def test_plugins_home_has_a_readme() -> None:
    """The home states its own contract — what belongs here and what does not."""
    assert (PLUGINS_DIR / "README.md").is_file()


def test_rule_7_forbids_core_packages_from_importing_plugins() -> None:
    rule = _rule_7()
    assert rule["type"] == "forbidden"
    assert set(rule["source_modules"]) == _CORE_SOURCE_MODULES


@pytest.mark.parametrize(
    ("distribution", "module"),
    _all_plugin_modules(),
    ids=[f"{d}:{m}" for d, m in _all_plugin_modules()] or None,
)
def test_every_plugin_module_is_covered(distribution: str, module: str) -> None:
    """A plugin absent from either list is silently unlinted or unprotected."""
    root_packages = ROOT_PYPROJECT["tool"]["importlinter"]["root_packages"]
    assert module in root_packages, (
        f"{distribution} ships {module!r}, which is missing from "
        "[tool.importlinter] root_packages — Rule 7 cannot see it"
    )
    forbidden = _rule_7()["forbidden_modules"]
    assert module in forbidden, (
        f"{distribution} ships {module!r}, which is missing from Rule 7's "
        "forbidden_modules — core packages may import it and lint will not object"
    )
    assert module in _rule(8)["source_modules"], (
        f"{distribution} ships {module!r}, which is missing from Rule 8's "
        "source_modules — it may import the kernel and lint will not object (D17)"
    )


@pytest.mark.parametrize("distribution", [d.name for d in _distributions()] or [""])
def test_every_plugin_is_a_workspace_member(distribution: str) -> None:
    """Membership is what puts a plugin under ruff, mypy --strict and pytest."""
    if not distribution:
        pytest.skip("no plugins/ distributions yet")
    members = ROOT_PYPROJECT["tool"]["uv"]["workspace"]["members"]
    assert f"plugins/{distribution}" in members
    data = tomllib.loads((PLUGINS_DIR / distribution / "pyproject.toml").read_text())
    sources = ROOT_PYPROJECT["tool"]["uv"]["sources"]
    assert sources.get(data["project"]["name"]) == {"workspace": True}


@pytest.mark.parametrize("distribution", [d.name for d in _distributions()] or [""])
def test_every_plugin_is_installed_by_a_dev_sync(distribution: str) -> None:
    """Membership lints a plugin; only a dependency edge *installs* it.

    `uv sync` resolves the root project's dependencies and groups and prunes
    everything else, so a workspace member nothing depends on is not merely
    skipped — it is uninstalled from an environment that already had it. That is
    exactly how `make bootstrap` silently removed `tamtree-connector-minio`,
    taking the `minio.*` nodes, its knowledge source and its credential type out
    of the running app, and taking its tests out of `pytest` with a collection
    error. The `dev` group is where the siblings earn their install, and a
    plugin missing from it announces nothing.
    """
    if not distribution:
        pytest.skip("no plugins/ distributions yet")
    name = tomllib.loads((PLUGINS_DIR / distribution / "pyproject.toml").read_text())["project"][
        "name"
    ]
    dev_group = ROOT_PYPROJECT["dependency-groups"]["dev"]
    declared = {str(entry).split("[")[0].strip() for entry in dev_group if isinstance(entry, str)}
    assert name in declared, (
        f"{distribution} is a workspace member but nothing in the root project depends on it, "
        f"so `uv sync` uninstalls it — add {name!r} to [dependency-groups] dev"
    )


@pytest.mark.parametrize("distribution", [d.name for d in _distributions()] or [""])
def test_every_plugin_ships_a_manifest_and_tests(distribution: str) -> None:
    """The README's "full distribution" rule, checked rather than asserted."""
    if not distribution:
        pytest.skip("no plugins/ distributions yet")
    root = PLUGINS_DIR / distribution
    assert (root / "README.md").is_file()
    assert (root / "tests").is_dir()
    manifests = [root / module / "tamtree-plugin.toml" for module in _module_names(root)]
    assert any(m.is_file() for m in manifests), (
        f"{distribution} must ship tamtree-plugin.toml inside its root import package — "
        "that is where the registry reads it from at boot"
    )
