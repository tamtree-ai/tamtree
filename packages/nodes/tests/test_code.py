"""P1.7 acceptance: the Code node kills on timeout and blocks network by
default; the SubprocessToolRuntime passes the §17.6 contract base."""

import time

import pytest
from tamtree_nodes import CodeNode, SubprocessToolRuntime
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, NodeConfigurationError, ToolLimits, ToolResult, ToolSpec
from tamtree_plugin_sdk.testing import ToolRuntimeContract


def _ctx(
    code: str | None, *, items: list[dict[str, object]] | None = None, **params: object
) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": [Item.model_validate(item) for item in (items or [])]},
        params={"language": "python", "code": code, **params},
    )


async def test_code_transforms_items() -> None:
    code = "items = [{'json': {'n': item['json']['n'] * 2}} for item in items]"
    ctx = _ctx(code, items=[{"json": {"n": 2}}, {"json": {"n": 5}}])
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 4}, {"n": 10}]


async def test_code_plain_dicts_are_wrapped_as_json() -> None:
    outputs = await CodeNode().execute(_ctx("items = [{'greeting': 'hi'}]"))
    assert [item.json_ for item in outputs["main"]] == [{"greeting": "hi"}]


async def test_code_user_prints_do_not_corrupt_the_result() -> None:
    code = "print('debug noise')\nitems = [{'ok': True}]"
    outputs = await CodeNode().execute(_ctx(code))
    assert [item.json_ for item in outputs["main"]] == [{"ok": True}]


async def test_the_node_reports_its_prints_to_the_step() -> None:
    # D16 (F): `report_logs` is what carries the capture out of the worker's log
    # and onto the `run_steps` row the run view reads. Before it, `ctx.logger`
    # was the only destination and it is an operator's view.
    ctx = _ctx("print('hello')\nitems = []")
    await CodeNode().execute(ctx)
    assert ctx.logs == ["hello"]


async def test_a_node_that_fails_still_reports_its_prints() -> None:
    # The ordering that makes this true: the node reports *before* it checks
    # `ok`. A success-only report cannot answer the question a failure is asked.
    ctx = _ctx("print('got here')\nraise ValueError('boom')")
    with pytest.raises(RuntimeError):
        await CodeNode().execute(ctx)
    assert ctx.logs == ["got here"]


async def test_a_step_that_printed_nothing_reports_an_empty_list() -> None:
    # `[]`, not "never called". The engine turns the difference into `[]` versus
    # `NULL` on the step row, which is how a Code step that printed nothing is
    # told apart from a Set node that could not have.
    ctx = _ctx("items = []")
    await CodeNode().execute(ctx)
    assert ctx.logs == []


async def test_code_kills_on_timeout() -> None:
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="timed out after 1s and was killed"):
        await CodeNode().execute(_ctx("import time\ntime.sleep(60)", timeout_s=1))
    assert time.monotonic() - started < 10  # killed, not run to completion


async def test_code_blocks_network_by_default() -> None:
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(_ctx(code))


async def test_code_allow_network_lifts_the_block() -> None:
    # Same connection attempt: with the flag on it reaches the socket layer
    # (refused/unreachable), not the sandbox's PermissionError.
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError) as excinfo:
        await CodeNode().execute(_ctx(code, allow_network=True))
    assert "network access is disabled" not in str(excinfo.value)


async def test_code_exception_surfaces_last_stderr_line() -> None:
    with pytest.raises(RuntimeError, match="ValueError: nope"):
        await CodeNode().execute(_ctx("raise ValueError('nope')"))


async def test_code_must_leave_items_a_list() -> None:
    with pytest.raises(RuntimeError, match="list of objects"):
        await CodeNode().execute(_ctx("items = 42"))


async def test_code_sees_resolved_input_data_as_inputs() -> None:
    # Rows arrive already `{{ }}`-resolved by the engine scope; the code reads
    # them under `inputs` (CN2).
    code = "items = [{'json': {'greeting': inputs['who']}}]"
    ctx = _ctx(code, input_data=[{"key": "who", "value": "world"}])
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"greeting": "world"}]


async def test_code_empty_input_data_is_fine() -> None:
    outputs = await CodeNode().execute(_ctx("items = [{'n': len(inputs)}]", input_data=[]))
    assert [item.json_ for item in outputs["main"]] == [{"n": 0}]


async def test_code_rejects_non_dict_input_rows() -> None:
    # `NodeConfigurationError`, not a bare RuntimeError: a bad Input Data row is
    # the author's to fix, and the category is what stops the run banner from
    # calling it an internal error.
    with pytest.raises(NodeConfigurationError, match="row needs a name and a value"):
        await CodeNode().execute(_ctx("items = []", input_data=[123]))


async def test_empty_code_passes_items_through_instead_of_failing() -> None:
    """A half-built step is a normal thing to save and test through, so an empty
    code box is a no-op, not a failed run.

    Pass-through and not zero items: a step that emits nothing emits no ports,
    which prunes everything downstream — an empty step mid-flow would silently
    delete the rest of it.
    """
    incoming: list[dict[str, object]] = [{"json": {"n": 1}}, {"json": {"n": 2}}]
    for blank in ("", "   ", "\n\t ", None):
        outputs = await CodeNode().execute(_ctx(blank, items=incoming))
        assert [item.json_ for item in outputs["main"]] == [{"n": 1}, {"n": 2}]


async def test_empty_code_needs_no_runtime_at_all() -> None:
    """The short-circuit is above the sandbox, so a blank step does not need a
    language runtime installed — a blank JavaScript step failing with "needs
    the Deno runtime" would be absurd."""
    outputs = await CodeNode().execute(_ctx("", language="javascript", items=[{"json": {"a": 1}}]))
    assert [item.json_ for item in outputs["main"]] == [{"a": 1}]


async def test_empty_code_with_no_input_emits_nothing_but_does_not_fail() -> None:
    outputs = await CodeNode().execute(_ctx(""))
    assert outputs["main"] == []


async def test_code_rejects_duplicate_input_names() -> None:
    with pytest.raises(NodeConfigurationError, match="can't share the name"):
        await CodeNode().execute(
            _ctx(
                "items = []",
                input_data=[{"key": "x", "value": 1}, {"key": "x", "value": 2}],
            )
        )


async def _run_code(code: str, **kw: object) -> ToolResult:
    runtime = SubprocessToolRuntime()
    return await runtime.execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "python", "code": code, "items": [], **kw},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )


async def test_code_captures_prints_as_logs() -> None:
    result = await _run_code("print('hello')\nprint('world')\nitems = [{'ok': 1}]")
    assert result.ok is True
    assert result.output is not None
    # Prints land in logs; the result channel (items) stays uncorrupted (T1.3).
    assert result.output["logs"] == ["hello", "world"]
    assert result.output["items"] == [{"ok": 1}]


async def test_code_logs_keep_only_the_capped_tail() -> None:
    result = await _run_code("for i in range(500):\n    print(i)\nitems = []")
    assert result.output is not None
    logs = result.output["logs"]
    assert logs[0].startswith("…")  # truncation notice prepended
    assert len(logs) == 201  # notice + last 200 lines
    assert logs[-1] == "499"


async def test_a_failed_step_keeps_what_it_printed_before_it_broke() -> None:
    """D16 (F): the half of a failure its author actually reads.

    Until this, a raise threw the output away with the run: `fail()` returned no
    `output` at all, and the only copy of those lines was inside a stderr blob
    the runtime scanned for its last line and then dropped.
    """
    result = await _run_code("print('step one')\nprint('step two')\nraise ValueError('boom')")
    assert result.ok is False
    assert result.error is not None and "boom" in result.error
    assert result.output is not None
    assert result.output["logs"] == ["step one", "step two"]


async def test_a_failed_step_that_printed_nothing_says_so() -> None:
    # `[]`, not absent: the launcher's envelope arrived and reported an empty
    # capture. A refusal that never reached a sandbox is the case that has no
    # `output` at all — see `test_non_code_kind_is_refused_in_v0`.
    result = await _run_code("raise ValueError('boom')")
    assert result.ok is False
    # …and, beside it, the line the code broke on — the envelope's other half.
    assert result.output == {"logs": [], "error_line": 1}


async def test_a_refusal_that_never_ran_code_reports_no_output_at_all() -> None:
    # The other side of the same rule: no sandbox ran, so there is nothing to
    # say about what it printed, and `None` says exactly that.
    result = await _run_code("items = []", language="brainfuck")
    assert result.ok is False
    assert result.output is None


async def test_failure_logs_are_capped_like_successful_ones() -> None:
    # A print inside a loop that then raises is the ordinary way a failed step
    # produces a lot of output — the same cap applies, through the same
    # `cap_logs`.
    result = await _run_code("for i in range(500):\n    print(i)\nraise ValueError('boom')")
    assert result.output is not None
    logs = result.output["logs"]
    assert logs[0].startswith("…")
    assert len(logs) == 201
    assert logs[-1] == "499"


# JavaScript is no longer refused — it landed in T2.2 on the Deno runtime, and
# its contract lives in `test_code_javascript.py`.


async def test_non_code_kind_is_refused_in_v0() -> None:
    runtime = SubprocessToolRuntime()
    result = await runtime.execute(
        ToolSpec(id="native:x", kind="native", entrypoint="echo"),
        {},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )
    assert result.ok is False


class TestSubprocessRuntimeContract(ToolRuntimeContract):
    """§17.6 normative refusal + dedup semantics."""

    def make_runtime(self) -> SubprocessToolRuntime:
        return SubprocessToolRuntime()


# --- I5 error copy (signed off at CP-C1: prefix, never replace) -------------


async def test_key_error_leads_with_a_plain_sentence_then_the_exception() -> None:
    result = await _run_code("items = [{'json': {'x': inputs['missing']}}]", inputs={})
    assert result.ok is False
    assert result.error is not None
    assert result.error.startswith("Your code asked for a field that isn't there.")
    assert "KeyError: 'missing'" in result.error  # the specific still survives


async def test_none_type_errors_get_the_empty_value_hint() -> None:
    result = await _run_code("items = None\nitems.append(1)")
    assert result.error is not None
    assert result.error.startswith("Something your code expected to have a value was empty.")


async def test_an_unrecognised_exception_is_left_alone() -> None:
    # The whole point of prefixing rather than replacing: a mapper that
    # paraphrases what it doesn't recognise invents confident nonsense.
    result = await _run_code("raise ValueError('a very specific thing went wrong')")
    assert result.error == "ValueError: a very specific thing went wrong"


async def test_a_bare_type_error_keeps_its_own_message() -> None:
    result = await _run_code("items = 1 + 'two'")
    assert result.error is not None
    assert result.error.startswith("TypeError")


async def test_code_reads_flow_variables_by_name() -> None:
    """§6.7: `variables` is a real binding, not a detour through Input Data.

    The reported failure this closes is an author writing `variables['x']`
    against a name they had to declare in Flow settings, an Input Data row, and
    the code — three places to disagree. One binding, one name."""
    ctx = NodeTestContext(
        inputs={"main": []},
        params={"language": "python", "code": "items = [{'n': variables['retries']}]"},
        variables={"retries": 3},
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 3}]


async def test_code_variables_binding_is_a_copy_not_a_write_channel() -> None:
    """D3(a): `Set Variable` stays the single writer.

    Assigning into the binding is legal Python and has to be — refusing it would
    need a proxy object whose failure mode is worse than the confusion. What
    must hold is that the write goes nowhere: no `variable_updates`, so the
    engine has nothing to lift onto the step."""
    ctx = NodeTestContext(
        inputs={"main": []},
        params={
            "language": "python",
            "code": "variables['retries'] = 99\nitems = [{'n': variables['retries']}]",
        },
        variables={"retries": 3},
    )
    outputs = await CodeNode().execute(ctx)
    # The mutation is visible inside the process...
    assert [item.json_ for item in outputs["main"]] == [{"n": 99}]
    # ...and reaches nothing outside it.
    assert ctx.variable_updates == {}
    assert ctx.variables() == {"retries": 3}


async def test_code_binds_empty_variables_when_the_flow_declares_none() -> None:
    """A flow with no variables binds `{}`, not a NameError. The empty case is
    the common one and it should read as "nothing here", not as a broken step."""
    ctx = NodeTestContext(
        inputs={"main": []},
        params={"language": "python", "code": "items = [{'n': len(variables)}]"},
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 0}]


@pytest.mark.parametrize(
    ("raw", "expected"), [(None, 30), ("", 30), (5, 5), ("60", 60), (-3, 1), (86_400, 900)]
)
def test_the_timeout_is_held_to_the_ceiling(raw: object, expected: int) -> None:
    """L1: the Timeout param becomes RLIMIT_CPU and the wall-clock deadline."""
    from tamtree_nodes.code import MAX_CODE_TIMEOUT_S, _clamp_timeout

    assert MAX_CODE_TIMEOUT_S == 900
    assert _clamp_timeout(raw) == expected
