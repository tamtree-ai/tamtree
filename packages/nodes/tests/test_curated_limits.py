"""A curated backend can decline the `RLIMIT_AS` ceiling (contracts 1.36.0).

`RLIMIT_AS` caps *virtual* address space. For ffmpeg that is a fair proxy for
memory; for a browser it is not even close — Chrome and V8 reserve terabytes of
address space against a working set under a gigabyte, so any cap a worker could
survive kills the child inside Node's own startup. `run_sandboxed` has always
had the escape hatch; until now `CuratedCliToolRuntime` had no way to reach it,
which meant a browser-based curated backend could not exist at all.

These tests are about the wiring, not about Chrome: that a backend's declared
value arrives at the sandbox unchanged, that the default is still on, and that
the decision is the backend's rather than the caller's.
"""

from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

import pytest
from pydantic import BaseModel, ConfigDict
from tamtree_nodes.curated import CuratedCliToolRuntime
from tamtree_plugin_sdk import ToolLimits, ToolSpec
from tamtree_plugin_sdk.curated import CompiledCommand, MediaLimits, Preset, PresetOutput
from tamtree_plugin_sdk.items import BinaryRef
from tamtree_plugin_sdk.testing.fakes import FakeBinaryStore


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Preset:
    name: str = "noop"
    params_model: type[BaseModel] = _Params

    def compile(self, *, binary: str, inputs: Sequence[str], params: BaseModel) -> CompiledCommand:
        return CompiledCommand(
            argv=[binary, *inputs],
            output=PresetOutput(attachment="media", rel_path="output.mp4", mime="video/mp4"),
        )


class _Backend:
    """A backend written the way a plugin writes one — no import from
    `tamtree_nodes`, instance attributes so the Protocol matches structurally."""

    def __init__(self, *, limit_address_space: bool) -> None:
        self.id: str = "probe"
        self.limits: MediaLimits = MediaLimits(
            fsize_bytes=1024,
            timeout_s=30,
            memory_mb=512,
            limit_address_space=limit_address_space,
        )
        self.presets: Mapping[str, Preset] = {"noop": _Preset()}

    def resolve_binary(self) -> str:
        return "/usr/bin/probe"


async def _run(monkeypatch: pytest.MonkeyPatch, *, limit_address_space: bool) -> dict[str, Any]:
    """Execute one curated render against a stubbed sandbox, returning the
    keyword arguments `run_sandboxed` was actually called with."""
    seen: dict[str, Any] = {}

    class _Result:
        timed_out = False
        returncode = 0
        stderr = b""
        output_files: ClassVar[dict[str, bytes]] = {"output.mp4": b"rendered"}

    async def fake_run_sandboxed(argv: Sequence[str], payload: bytes, **kwargs: Any) -> Any:
        seen.update(kwargs)
        seen["argv"] = list(argv)
        return _Result()

    monkeypatch.setattr("tamtree_nodes.curated.run_sandboxed", fake_run_sandboxed)
    monkeypatch.delenv("TAMTREE_DEPLOYMENT_PROFILE", raising=False)

    binaries: dict[str, bytes] = {"ws/ws_test/binary/in_0": b"input bytes"}
    store = FakeBinaryStore(workspace_id="ws_test", binaries=binaries)
    ref = BinaryRef(
        id="in_0",
        file_name="clip.mp4",
        mime_type="video/mp4",
        size_bytes=11,
        storage_key="ws/ws_test/binary/in_0",
    )
    runtime = CuratedCliToolRuntime({"probe": _Backend(limit_address_space=limit_address_space)})
    result = await runtime.execute(
        ToolSpec(id="t1", kind="curated", entrypoint="probe"),
        {"preset": "noop", "params": {}, "inputs": [ref.model_dump(mode="json")]},
        workspace_id="ws_test",
        idempotency_key=None,
        limits=ToolLimits(network="off"),
        binary_store=store,
    )
    assert result.ok, result.error
    return seen


async def test_a_backend_that_declines_the_address_space_cap_gets_its_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = await _run(monkeypatch, limit_address_space=False)
    assert seen["limit_address_space"] is False
    # The memory figure still rides along — it is the declared working-set size
    # an operator sizes a worker by, even where it is not enforced as a rlimit.
    assert seen["memory_mb"] == 512


async def test_the_cap_is_still_on_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = await _run(monkeypatch, limit_address_space=True)
    assert seen["limit_address_space"] is True


def test_media_limits_defaults_to_enforcing_it() -> None:
    """Additive by construction: every existing three-argument `MediaLimits`
    keeps the behaviour it had, so no in-tree or published backend changes."""
    assert MediaLimits(fsize_bytes=1, timeout_s=1, memory_mb=1).limit_address_space is True


def test_the_node_cannot_reach_it() -> None:
    """It is a backend-declared property, not a tool input. A workspace author
    who could switch off a resource control by passing a param would make the
    control advisory — so the runtime reads it from the backend and the preset's
    `params_model` forbids the extra knob."""
    with pytest.raises(ValueError):
        _Params(**{"limit_address_space": False})
