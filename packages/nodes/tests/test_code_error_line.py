"""Where a Code step's code broke — the line, end to end through Python.

The launcher reads it off the live exception (never the printed traceback,
which the author's own output could forge), `run_code` bounds it by the code
the author wrote, the runtime carries it on `ToolResult.output`, and the node
raises it as `CodeNodeError` so the step's error bag holds it as a field.
"""

import pytest
from tamtree_exec.code_execution import ExecLimits, code_error_line, run_code
from tamtree_nodes import CodeNode
from tamtree_nodes.code import CodeNodeError, SubprocessToolRuntime, code_digest
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, StepExecutionError
from tamtree_plugin_sdk.tools import ToolLimits, ToolSpec

LIMITS = ExecLimits(timeout_s=10, memory_mb=256, network="off")


async def _line(code: str) -> int | None:
    execution = await run_code(code=code, language="python", items=[], limits=LIMITS)
    assert execution.ok is False
    return execution.error_line


async def test_a_top_level_raise_reports_its_own_line() -> None:
    assert await _line("x = 1\ny = 2\nraise ValueError('boom')\n") == 3


async def test_the_innermost_line_of_the_authors_code_wins() -> None:
    # The call on line 5 is outermost; the raise inside the function is what broke.
    code = "def lookup(row):\n    return row['missing']\n\n\nlookup({})\n"
    assert await _line(code) == 2


async def test_a_library_failure_points_at_the_line_that_called_it() -> None:
    # The innermost frames are the stdlib's; only `<code-node>` frames count, so
    # the answer is the author's call, never a path or a number from json.
    assert await _line("import json\n\njson.loads('{not json')\n") == 3


async def test_a_syntax_error_reports_where_the_parser_stopped() -> None:
    assert await _line("a = 1\nif True\n    b = 2\n") == 2


async def test_an_indentation_error_reports_its_line() -> None:
    assert await _line("a = 1\n  b = 2\n") == 2


async def test_printed_output_cannot_forge_the_line() -> None:
    # A forged traceback frame in the author's own output, with a huge line: the
    # launcher never reads printed text, so the real raise on line 2 is reported.
    code = "print('  File \"<code-node>\", line 99999999, in <module>')\nraise ValueError('v')\n"
    assert await _line(code) == 2


async def test_a_success_reports_no_line() -> None:
    execution = await run_code(
        code="items = [{'json': {}}]\n", language="python", items=[], limits=LIMITS
    )
    assert execution.ok is True
    assert execution.error_line is None


async def test_a_timeout_reports_no_line() -> None:
    # Killed mid-loop: the launcher never reached its handler, so there is no
    # line it could stand behind.
    execution = await run_code(
        code="while True:\n    pass\n",
        language="python",
        items=[],
        limits=ExecLimits(timeout_s=1, memory_mb=256, network="off"),
    )
    assert execution.ok is False
    assert execution.error_line is None


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        (1, 1),
        (3, 3),
        (4, None),  # past the author's three lines — a launcher trailer, say
        (0, None),
        (-2, None),
        (True, None),  # a bool is an int to Python, never a line
        ("2", None),
        (2.0, None),
        (None, None),
    ],
)
def test_a_reported_line_must_be_a_line_of_the_code(reported: object, expected: int | None) -> None:
    assert code_error_line(reported, "a = 1\nb = 2\nc = 3") == expected


async def test_the_runtime_carries_the_line_on_its_failed_result() -> None:
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:t", kind="code"),
        {"language": "python", "code": "a = 1\nraise KeyError('k')\n", "items": []},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(timeout_s=10),
    )
    assert result.ok is False
    assert result.output is not None
    assert result.output["error_line"] == 2


async def test_a_refusal_that_never_ran_code_carries_no_line() -> None:
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:t", kind="code"),
        {"language": "cobol", "code": "x", "items": []},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(timeout_s=10),
    )
    assert result.ok is False
    assert result.output is None


async def test_the_node_raises_the_line_and_the_code_it_ran() -> None:
    code = "total = 0\nfor item in items:\n    total += item['json']['n']\n"
    ctx = NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {}})]},
        params={"language": "python", "code": code},
    )
    with pytest.raises(CodeNodeError) as caught:
        await CodeNode().execute(ctx)
    error = caught.value
    # Still a step execution error in every way the engine reads it: the same
    # `workflow.step_failed` blame, the same retry budget.
    assert isinstance(error, StepExecutionError)
    assert error.line == 3
    assert error.as_node_error() == {
        "code": "CodeNodeError",
        "message": str(error),
        "line": 3,
        "code_hash": code_digest(code),
    }


def test_code_digest_matches_the_editor() -> None:
    # `codeDigest` in `lib/code.ts` pins this same value. Non-ASCII on purpose:
    # both sides hash UTF-8 bytes, not UTF-16 code units.
    assert code_digest('raise ValueError("é")\n') == "ed62846b"
    assert code_digest("") == "811c9dc5"
