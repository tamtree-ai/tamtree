"""D11: a curated tool is a *registration*, not an import.

The seam these tests pin: a backend contributed through
`tamtree.curated_backends` reaches `CuratedCliToolRuntime` without the
contributing package ever touching the sandbox, and the two ways that merge can
go quietly wrong — a duplicate id, and a backend whose registered name and own
`id` disagree — are refusals rather than silent precedence.

Nothing here runs a render: what is under test is composition, and composition
is checkable with no binary installed.
"""

from collections.abc import Mapping, Sequence

import pytest
from pydantic import BaseModel
from tamtree_nodes.curated import CuratedCliToolRuntime
from tamtree_nodes.ffmpeg import FfmpegBackend
from tamtree_plugin_sdk import (
    CompiledCommand,
    MediaLimits,
    Preset,
    PresetOutput,
    ToolLimits,
    ToolSpec,
)


class _Params(BaseModel):
    pass


class _Preset:
    name: str = "render"
    params_model: type[BaseModel] = _Params

    def compile(self, *, binary: str, inputs: Sequence[str], params: BaseModel) -> CompiledCommand:
        return CompiledCommand(
            argv=[binary, *inputs, "out.mp4"],
            output=PresetOutput(attachment="media", rel_path="out.mp4", mime="video/mp4"),
        )


class _Backend:
    """A contributed backend, written the way a plugin would write one: plain
    attributes, no import from this package."""

    def __init__(self, backend_id: str = "remotion") -> None:
        self.id: str = backend_id
        self.limits: MediaLimits = MediaLimits(fsize_bytes=1024, timeout_s=10, memory_mb=64)
        self.presets: Mapping[str, Preset] = {"render": _Preset()}

    def resolve_binary(self) -> str:
        raise RuntimeError("not installed on this worker")


def test_a_contributed_backend_becomes_reachable_by_its_id() -> None:
    runtime = CuratedCliToolRuntime()
    runtime.register_backends({"remotion": _Backend()})

    assert "remotion" in runtime._registry


def test_the_in_tree_and_contributed_backends_merge() -> None:
    """Core's ffmpeg arrives by the same route a plugin's does, so the merge has
    to hold both rather than one replacing the other."""
    runtime = CuratedCliToolRuntime()
    runtime.register_backends({"ffmpeg": FfmpegBackend(), "remotion": _Backend()})

    assert sorted(runtime._registry) == ["ffmpeg", "remotion"]


def test_a_duplicate_id_is_refused_rather_than_resolved() -> None:
    """Neither claimant is more authoritative, so there is no ordering to appeal
    to — and picking one silently would hand a workspace a different renderer
    than the tool it thinks it is calling."""
    runtime = CuratedCliToolRuntime({"remotion": _Backend()})

    with pytest.raises(ValueError, match="two curated backends claim"):
        runtime.register_backends({"remotion": _Backend()})


def test_re_registering_the_same_object_is_not_a_clash() -> None:
    """Boot may compose twice (worker and studio share this wiring); the same
    backend arriving again is idempotent, not a conflict."""
    backend = _Backend()
    runtime = CuratedCliToolRuntime({"remotion": backend})

    runtime.register_backends({"remotion": backend})

    assert runtime._registry["remotion"] is backend


def test_a_name_that_disagrees_with_the_id_is_refused() -> None:
    """`id` is what every refusal message names. A backend reachable as `x`
    while calling itself `y` produces errors nobody can act on."""
    runtime = CuratedCliToolRuntime()

    with pytest.raises(ValueError, match="calls itself"):
        runtime.register_backends({"remotion": _Backend("something-else")})


async def test_an_unavailable_binary_is_a_clean_failure_not_a_traceback() -> None:
    """A contributed backend cannot raise `MissingRuntime` — that class lives in
    this package, not the SDK — so its own exception has to be reported as the
    tool being unavailable rather than escaping through the engine."""
    runtime = CuratedCliToolRuntime({"remotion": _Backend()})

    result = await runtime.execute(
        ToolSpec(id="t", kind="curated", entrypoint="remotion"),
        {"preset": "render", "inputs": [{"id": "x"}]},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(network="off"),
    )

    assert not result.ok
    assert result.error is not None
    assert "not available on this worker" in result.error
