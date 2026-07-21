"""B3 — code-first projects: `tamtree.yaml` → `compile_project` → `dist/`.

Covers the compile front-end proper (the scaffold round-trip lives in the server
suite, which can import both the renderer and the compiler): a hand-written
project compiles to canonical YAML, compilation is deterministic and prunes stale
outputs, and manifest/entrypoint/graph errors surface as plain `ProjectError`s
(an invalid *graph* still raises the engine validator's error).
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from tamtree_authoring.project import (
    ProjectError,
    compile_project,
    load_project_config,
    write_dist,
)
from tamtree_engine.graph import FlowValidationError

_CREW_SRC = textwrap.dedent(
    """
    from tamtree_authoring import Crew

    def build():
        crew = Crew("demo")
        crew.agent("assistant", name="assistant")
        return crew
    """
)


def _project(
    tmp_path: Path, pkg: str, *, src: str = _CREW_SRC, manifest: str | None = None
) -> Path:
    """Write a minimal code project under tmp_path and return its root. `pkg` is
    unique per test so importlib's module cache never collides across projects."""
    (tmp_path / "src" / pkg).mkdir(parents=True)
    (tmp_path / "src" / pkg / "__init__.py").write_text("")
    (tmp_path / "src" / pkg / "crew.py").write_text(src)
    (tmp_path / "tamtree.yaml").write_text(
        manifest
        if manifest is not None
        else textwrap.dedent(
            f"""
            name: demo
            src: src
            dist: dist
            build:
              - name: demo
                entrypoint: {pkg}.crew:build
            """
        )
    )
    return tmp_path


def test_compile_project_emits_canonical_flow(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_ok")
    outputs = compile_project(root)
    assert list(outputs) == ["flows/demo.yaml"]
    yaml_text = outputs["flows/demo.yaml"]
    assert "kind: Flow" in yaml_text
    assert "flow_type: crew" in yaml_text
    assert "agent_id: assistant" in yaml_text


def test_compilation_is_deterministic(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_det")
    assert compile_project(root) == compile_project(root)


def test_write_dist_materializes_and_prunes(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_dist")
    # a stale artifact from a previous compile must be pruned
    stale = root / "dist" / "flows" / "old.yaml"
    stale.parent.mkdir(parents=True)
    stale.write_text("stale: true\n")

    written = write_dist(root, compile_project(root))

    assert written == ["flows/demo.yaml"]
    assert (root / "dist" / "flows" / "demo.yaml").is_file()
    assert not stale.exists()


def test_missing_manifest_is_project_error(tmp_path: Path) -> None:
    with pytest.raises(ProjectError, match=r"no tamtree\.yaml"):
        compile_project(tmp_path)


def test_unknown_entrypoint_attr_is_project_error(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_attr")
    (root / "tamtree.yaml").write_text(
        textwrap.dedent(
            """
            name: demo
            build:
              - name: demo
                entrypoint: proj_attr.crew:nope
            """
        )
    )
    with pytest.raises(ProjectError, match="no attribute 'nope'"):
        compile_project(root)


def test_entrypoint_not_returning_builder_is_project_error(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_bad", src="def build():\n    return 42\n")
    with pytest.raises(ProjectError, match="expected a Pipeline or Crew"):
        compile_project(root)


def test_duplicate_target_names_rejected(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_dup")
    (root / "tamtree.yaml").write_text(
        textwrap.dedent(
            """
            name: demo
            build:
              - name: demo
                entrypoint: proj_dup.crew:build
              - name: demo
                entrypoint: proj_dup.crew:build
            """
        )
    )
    with pytest.raises(ProjectError, match="duplicate build target"):
        compile_project(root)


def test_invalid_graph_raises_validator_error(tmp_path: Path) -> None:
    cyclic = textwrap.dedent(
        """
        from tamtree_authoring import Pipeline, node

        def build():
            flow = Pipeline("cyclic")
            a = flow.add(node("tamtree.set", name="a"))
            b = flow.add(node("tamtree.set", name="b"))
            a >> b
            b >> a
            return flow
        """
    )
    root = _project(tmp_path, "proj_cycle", src=cyclic)
    with pytest.raises(FlowValidationError, match="cycle"):
        compile_project(root)


def test_extra_manifest_key_rejected(tmp_path: Path) -> None:
    root = _project(tmp_path, "proj_extra")
    (root / "tamtree.yaml").write_text("name: demo\nbogus: 1\nbuild: []\n")
    with pytest.raises(ProjectError, match="invalid"):
        load_project_config(root)
