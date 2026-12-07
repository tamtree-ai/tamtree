"""Knowledge indexing 3.2: the image ships the Qdrant and OpenSearch adapters.

`make ci-smoke` proves it against a built image (`scripts/deploy_smoke.py`
lists the vector-store extensions). This is the cheap half that runs with
every test pass: the two places that decide what the image contains still say
so, and a plugin installed in this environment is one the registry finds.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from tamtree_kernel import PluginRegistry

_ROOT = Path(__file__).resolve().parents[3]
_ADAPTERS = ("tamtree-vectorstore-qdrant", "tamtree-vectorstore-opensearch")


def test_the_root_project_requests_both_adapters() -> None:
    project = tomllib.loads((_ROOT / "pyproject.toml").read_text())["project"]
    server = [dep for dep in project["dependencies"] if dep.startswith("tamtree-server[")]
    assert server, "the root project no longer requests tamtree-server extras"
    extras = {extra.strip() for extra in server[0].split("[", 1)[1].rstrip("]").split(",")}
    assert {"qdrant", "opensearch"} <= extras


def test_the_dockerfile_copies_both_adapters() -> None:
    dockerfile = (_ROOT / "deploy" / "docker" / "Dockerfile").read_text()
    for name in _ADAPTERS:
        assert f"COPY plugins/{name} plugins/{name}" in dockerfile, name


def test_the_registry_finds_both() -> None:
    registry = PluginRegistry()
    registry.discover()
    assert {"qdrant", "opensearch"} <= set(registry.vector_stores())
