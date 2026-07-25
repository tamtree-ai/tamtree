"""Code-first project layout + `tamtree compile` (DP-B/B3).

A code project is a directory with a `tamtree.yaml` manifest naming one or more
**build targets** — each an `entrypoint` (a `module:callable` that returns a
`Pipeline`/`Crew` builder) and the `name` its compiled flow is written under.
`compile_project` imports each entrypoint (with the project's `src/` on the path),
compiles the returned builder through the *same* compiler the editor's saves flow
through, and returns canonical §17.10 YAML keyed by its Git-sync path
(`flows/<name>.yaml`). `write_dist` materializes that under `dist/`.

Determinism (guardrail 4): same source + same installed NodeManifests ⇒
byte-identical YAML, so `tamtree compile && git diff --exit-code dist/` is a clean
CI gate. This module runs **only** in the developer's own environment — no Tamtree
service imports it (import-linter Rule 6); the only thing that crosses the API is
the compiled YAML `write_dist` leaves in `dist/`.
"""

from __future__ import annotations

import contextlib
import importlib
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, ValidationError

from tamtree_authoring.builders import _FlowBuilder
from tamtree_authoring.compiler import compile_flow, to_yaml

__all__ = [
    "PROJECT_FILE",
    "BuildTarget",
    "ProjectConfig",
    "ProjectError",
    "compile_project",
    "load_project_config",
    "write_dist",
]

PROJECT_FILE = "tamtree.yaml"

# The compiler emits one `kind: Flow` resource per target; Git sync files it under
# `flows/` (the WS7 layout `tamtree push` walks). Kept as the single managed
# subtree so `write_dist` can prune stale outputs without touching anything else.
_FLOWS_DIR = "flows"


class ProjectError(Exception):
    """The project manifest or a build target is unusable — a plain-language
    message the CLI prints verbatim (never a traceback)."""


class BuildTarget(BaseModel):
    """One compiled flow: `entrypoint` (`module:callable` returning a builder) →
    `flows/<name>.yaml`."""

    model_config = {"extra": "forbid"}

    name: str = Field(description="resource name the compiled flow is written under")
    entrypoint: str = Field(description="'module:callable' returning a Pipeline/Crew builder")
    display_name: str | None = None


class ProjectConfig(BaseModel):
    """`tamtree.yaml` — a code-first Tamtree project."""

    model_config = {"extra": "forbid"}

    name: str
    src: str = "src"
    dist: str = "dist"
    build: list[BuildTarget] = Field(default_factory=list)


def load_project_config(root: Path) -> ProjectConfig:
    """Parse `<root>/tamtree.yaml` into a validated `ProjectConfig`."""
    manifest = root / PROJECT_FILE
    if not manifest.is_file():
        raise ProjectError(
            f"no {PROJECT_FILE} in {root} — is this a code project? "
            f"scaffold one with `tamtree new crew --python <name>`"
        )
    try:
        raw = yaml.safe_load(manifest.read_text()) or {}
    except yaml.YAMLError as exc:
        raise ProjectError(f"{PROJECT_FILE} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ProjectError(f"{PROJECT_FILE} must be a mapping (name/src/dist/build)")
    try:
        return ProjectConfig.model_validate(raw)
    except ValidationError as exc:
        raise ProjectError(f"{PROJECT_FILE} is invalid:\n{exc}") from exc


@contextmanager
def _prepended_sys_path(directory: Path) -> Iterator[None]:
    entry = str(directory)
    sys.path.insert(0, entry)
    try:
        yield
    finally:
        with contextlib.suppress(ValueError):
            sys.path.remove(entry)


def _load_builder(entrypoint: str) -> _FlowBuilder:
    """Import `module:callable`, call it with no args, and return the builder it
    produced. Any import/attribute/call failure becomes a `ProjectError`."""
    if ":" not in entrypoint:
        raise ProjectError(
            f"entrypoint {entrypoint!r} must be 'module:callable' (e.g. 'my_crew.crew:build')"
        )
    module_name, _, attr = entrypoint.partition(":")
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise ProjectError(f"cannot import {module_name!r} from the project's src: {exc}") from exc
    try:
        factory = getattr(module, attr)
    except AttributeError as exc:
        raise ProjectError(f"{module_name!r} has no attribute {attr!r}") from exc
    if not callable(factory):
        raise ProjectError(f"entrypoint {entrypoint!r} is not callable")
    result = factory()
    if not isinstance(result, _FlowBuilder):
        raise ProjectError(
            f"entrypoint {entrypoint!r} returned {type(result).__name__}, "
            "expected a Pipeline or Crew builder"
        )
    return result


def compile_project(root: Path) -> dict[str, str]:
    """Compile every build target to canonical YAML, keyed by Git-sync path.

    Returns `{"flows/<name>.yaml": <yaml>}`. Raises `ProjectError` for a bad
    manifest/entrypoint; an invalid *graph* raises the engine validator's error
    (guardrail 3 — the compiler never reimplements validation).
    """
    config = load_project_config(root)
    src_dir = (root / config.src).resolve()
    outputs: dict[str, str] = {}
    seen: set[str] = set()
    with _prepended_sys_path(src_dir):
        for target in config.build:
            if target.name in seen:
                raise ProjectError(f"duplicate build target name {target.name!r}")
            seen.add(target.name)
            builder = _load_builder(target.entrypoint)
            definition = compile_flow(builder)
            # Stamp provenance (B4): a code-project flow is code-managed, so the
            # studio guards hand-edits and a push records the repo as its source.
            outputs[f"{_FLOWS_DIR}/{target.name}.yaml"] = to_yaml(
                definition,
                name=target.name,
                display_name=target.display_name,
                managed_by="code",
            )
    return outputs


def write_dist(root: Path, outputs: dict[str, str]) -> list[str]:
    """Write compiled outputs under `<root>/<dist>/`, pruning stale `flows/*.yaml`
    it no longer produces. Returns the written relative paths, sorted."""
    config = load_project_config(root)
    dist_dir = root / config.dist
    managed = dist_dir / _FLOWS_DIR
    keep = set(outputs)
    if managed.is_dir():
        for stale in managed.glob("*.yaml"):
            if f"{_FLOWS_DIR}/{stale.name}" not in keep:
                stale.unlink()
    written: list[str] = []
    for rel, content in sorted(outputs.items()):
        dest = dist_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content)
        written.append(rel)
    return written
