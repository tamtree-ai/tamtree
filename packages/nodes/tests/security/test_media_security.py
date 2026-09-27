"""ST-16 (T7b): the curated preset surface is injection-proof.

A Media node is *not* a way to run an arbitrary ffmpeg command. Every knob is a
bounded int/enum validated before any argv exists, the argv is a fixed list (exec,
never a shell), and the only strings interpolated into the `-filter_complex`
graph are validated integers. These tests hold that line: a hostile parameter is
rejected and never reaches ffmpeg as an argument or a filter fragment.
"""

import pytest
from pydantic import ValidationError
from tamtree_nodes.curated import CuratedCliToolRuntime
from tamtree_nodes.ffmpeg import ConcatParams, ConcatPreset, FfmpegBackend
from tamtree_plugin_sdk import ToolLimits, ToolSpec
from tamtree_plugin_sdk.testing import FakeContext

pytestmark = pytest.mark.code_security


# A parameter that would be catastrophic if it reached a shell or a raw
# filtergraph: shell metacharacters, an ffmpeg output-file arg, a filter escape.
_HOSTILE_VALUES = [
    "1080; rm -rf /",
    "1080 -y /etc/passwd",
    "[0:v]crop=iw:ih[x];[x]",
    "$(id)",
    "`id`",
    "1080|cat /etc/passwd",
]


@pytest.mark.parametrize("value", _HOSTILE_VALUES)
def test_st_16_hostile_dimension_is_rejected_by_the_schema(value: str) -> None:
    # The security boundary is the params model: a non-int width never validates,
    # so `compile` (and any argv) is never reached.
    with pytest.raises(ValidationError):
        ConcatParams(width=value)  # type: ignore[arg-type]


def test_st_16_unknown_parameter_cannot_smuggle_a_flag() -> None:
    # `extra="forbid"`: there is no param through which a raw ffmpeg flag (a
    # second output, a `-vf`, an `-f`) could be added.
    with pytest.raises(ValidationError):
        ConcatParams(vf="movie=/etc/passwd")  # type: ignore[call-arg]


def test_st_16_out_of_range_dimension_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ConcatParams(width=99999)  # above the 7680 ceiling
    with pytest.raises(ValidationError):
        ConcatParams(fps=0)


def test_st_16_compiled_argv_is_a_fixed_list_exec_never_a_shell() -> None:
    # The command is a list (passed to exec, never a shell), and every element is
    # a plain string. There is no shell to interpret metacharacters, so the
    # filtergraph's own separators (';', ',', '[', ']') are inert data.
    cmd = ConcatPreset().compile(
        binary="/usr/bin/ffmpeg",
        inputs=["_in/0.mp4", "_in/1.mp4"],
        params=ConcatParams(width=720, height=1280, fps=24),
    )
    assert isinstance(cmd.argv, list)
    assert all(isinstance(token, str) for token in cmd.argv)
    assert cmd.argv[0] == "/usr/bin/ffmpeg"


def test_st_16_filtergraph_is_fully_determined_by_the_validated_ints() -> None:
    # The strongest injection proof: for given validated params the entire
    # `-filter_complex` string is deterministic and built only from those ints —
    # there is no slot a user string could occupy. Change a knob, and only the
    # integers move; nothing else can.
    cmd = ConcatPreset().compile(
        binary="/usr/bin/ffmpeg",
        inputs=["_in/0.mp4", "_in/1.mp4"],
        params=ConcatParams(width=720, height=1280, fps=24),
    )
    graph = cmd.argv[cmd.argv.index("-filter_complex") + 1]
    per_input = (
        "scale=720:1280:force_original_aspect_ratio=decrease,"
        "pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
    )
    expected = (
        f"[0:v]{per_input}[v0];[1:v]{per_input}[v1];"
        "[v0][0:a][v1][1:a]concat=n=2:v=1:a=1[outv][outa]"
    )
    assert graph == expected


async def test_st_16_runtime_refuses_hostile_params_before_executing() -> None:
    # End-to-end at the runtime boundary: a hostile params dict is rejected with a
    # validation error and no ffmpeg process is ever spawned (the result is a
    # clean failure, not a render).
    runtime = CuratedCliToolRuntime({"ffmpeg": FfmpegBackend()})
    ctx = FakeContext()
    ref = await ctx.put_binary(b"not-a-real-clip", "video/mp4", "x.mp4")
    result = await runtime.execute(
        ToolSpec(id="media:test", kind="curated", entrypoint="ffmpeg"),
        {
            "backend": "ffmpeg",
            "preset": "concat",
            "params": {"width": "1080; rm -rf /", "height": 1920},
            "inputs": [ref.model_dump(mode="json"), ref.model_dump(mode="json")],
        },
        workspace_id="ws_test",
        idempotency_key=None,
        limits=ToolLimits(network="off"),
        binary_store=ctx,
    )
    assert result.ok is False
    assert result.error is not None
    assert "invalid parameters" in result.error
