"""T2.2 acceptance: JavaScript runs the same contract as Python (CN4).

The Deno binary is a worker dependency, not a Python one, so every test here
skips cleanly where it isn't installed — but the "missing runtime" test runs
everywhere, because a clear error when it is absent is itself the contract.
"""

import os
import shutil

import pytest
from tamtree_exec.code_execution import MissingRuntime, deno_binary
from tamtree_nodes import CodeNode, SubprocessToolRuntime
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, NodeConfigurationError, ToolLimits, ToolSpec

needs_deno = pytest.mark.skipif(
    shutil.which("deno") is None and not os.environ.get("TAMTREE_DENO_BIN"),
    reason="Deno is not installed on this machine",
)


def _ctx(
    code: str, *, items: list[dict[str, object]] | None = None, **params: object
) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": [Item.model_validate(item) for item in (items or [])]},
        params={"language": "javascript", "code": code, **params},
    )


@needs_deno
async def test_javascript_transforms_items() -> None:
    code = "items = items.map((item) => ({ json: { n: item.json.n * 2 } }));"
    ctx = _ctx(code, items=[{"json": {"n": 2}}, {"json": {"n": 5}}])
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 4}, {"n": 10}]


@needs_deno
async def test_javascript_sees_resolved_input_data_as_inputs() -> None:
    code = "items = [{ json: { greeting: `hello ${inputs.name}` } }];"
    outputs = await CodeNode().execute(_ctx(code, input_data=[{"key": "name", "value": "ada"}]))
    assert [item.json_ for item in outputs["main"]] == [{"greeting": "hello ada"}]


@needs_deno
async def test_javascript_supports_top_level_await() -> None:
    code = "const v = await Promise.resolve(7);\nitems = [{ json: { v } }];"
    outputs = await CodeNode().execute(_ctx(code))
    assert [item.json_ for item in outputs["main"]] == [{"v": 7}]


@needs_deno
async def test_javascript_console_output_is_captured_not_leaked() -> None:
    code = "console.log('one', { two: 2 });\nconsole.error('three');\nitems = [{ json: {} }];"
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "javascript", "code": code, "items": [], "inputs": {}},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )
    assert result.ok, result.error
    assert result.output is not None
    assert result.output["logs"] == ["one { two: 2 }", "three"]
    # The result channel stayed clean JSON despite the console writes.
    assert result.output["items"] == [{"json": {}}]


@needs_deno
async def test_javascript_console_output_survives_a_throw() -> None:
    """The Python arm's contract, on the other launcher: what the code logged
    before it threw comes back beside the error, not instead of it."""
    code = "console.log('before');\nthrow new Error('boom');"
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "javascript", "code": code, "items": [], "inputs": {}},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )
    assert result.ok is False
    assert result.output is not None
    assert result.output["logs"] == ["before"]
    assert result.error == "Error: boom"


@needs_deno
async def test_javascript_blocks_network_by_default() -> None:
    code = "await fetch('http://example.com/');"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(_ctx(code))


@needs_deno
async def test_javascript_allow_network_lifts_the_block() -> None:
    code = "await fetch('http://127.0.0.1:9/');"
    with pytest.raises(RuntimeError) as excinfo:
        await CodeNode().execute(_ctx(code, allow_network=True))
    assert "network access is disabled" not in str(excinfo.value)


@needs_deno
async def test_javascript_cannot_read_outside_its_scratch_dir() -> None:
    code = "await Deno.readTextFile('/etc/hosts');\nitems = [];"
    with pytest.raises(RuntimeError, match="sandbox blocked that operation"):
        await CodeNode().execute(_ctx(code))


@needs_deno
async def test_javascript_can_use_its_scratch_dir() -> None:
    code = (
        "await Deno.writeTextFile('scratch.txt', 'ok');\n"
        "items = [{ json: { read: await Deno.readTextFile('scratch.txt') } }];"
    )
    outputs = await CodeNode().execute(_ctx(code))
    assert [item.json_ for item in outputs["main"]] == [{"read": "ok"}]


@needs_deno
async def test_javascript_cannot_spawn_a_subprocess() -> None:
    code = "new Deno.Command('sh', { args: ['-c', 'echo hi'] }).outputSync();\nitems = [];"
    with pytest.raises(RuntimeError, match="sandbox blocked that operation"):
        await CodeNode().execute(_ctx(code))


@needs_deno
async def test_javascript_error_leads_with_the_codes_own_message() -> None:
    code = "throw new TypeError('bad shape');"
    with pytest.raises(RuntimeError) as excinfo:
        await CodeNode().execute(_ctx(code))
    message = str(excinfo.value)
    assert "TypeError: bad shape" in message
    # I5: no Deno stack frames naming our launcher file.
    assert "_tamtree_launcher" not in message


@needs_deno
async def test_javascript_failure_keeps_what_it_printed_first() -> None:
    """D16 (F), the JavaScript half of it.

    The two launchers write different failure text to stderr — Python a
    traceback, Deno one built sentence — and neither is separable from the
    user's own output once they share a stream. Both now put the capture on the
    result channel instead, which is the launcher's alone, so this assertion is
    the same one the Python suite makes.
    """
    code = "console.log('one');\nconsole.error('two');\nthrow new TypeError('bad shape');"
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "javascript", "code": code, "items": [], "inputs": {}},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )
    assert result.ok is False
    assert result.error is not None and "TypeError: bad shape" in result.error
    assert result.output is not None
    assert result.output["logs"] == ["one", "two"]


@needs_deno
async def test_javascript_times_out_and_is_killed() -> None:
    code = "await new Promise((resolve) => setTimeout(resolve, 60000));"
    with pytest.raises(RuntimeError, match="timed out after 1s and was killed"):
        await CodeNode().execute(_ctx(code, timeout_s=1))


async def test_unknown_language_names_the_supported_ones() -> None:
    with pytest.raises(NodeConfigurationError, match="choose one of: javascript, python"):
        await CodeNode().execute(_ctx("items = []", language="ruby"))


def test_missing_deno_is_a_plain_language_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAMTREE_DENO_BIN", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(MissingRuntime, match="needs the Deno runtime installed"):
        deno_binary()


async def test_python_is_unchanged_by_the_javascript_path() -> None:
    ctx = NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {"n": 1}})]},
        params={
            "language": "python",
            "code": "items = [{'json': {'n': item['json']['n'] + 1}} for item in items]",
        },
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 2}]


@needs_deno
async def test_javascript_reads_flow_variables_by_name() -> None:
    """CN4: the `variables` binding is the same contract in both languages — a
    feature that works in Python and not in JavaScript is a worse answer than
    one that exists in neither."""
    ctx = NodeTestContext(
        inputs={"main": []},
        params={
            "language": "javascript",
            "code": "items = [{ json: { n: variables.retries } }];",
        },
        variables={"retries": 3},
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 3}]


@needs_deno
async def test_javascript_variables_binding_is_a_copy() -> None:
    """D3(a) in JavaScript: assigning into the object is legal and goes
    nowhere. `Set Variable` remains the single writer."""
    ctx = NodeTestContext(
        inputs={"main": []},
        params={
            "language": "javascript",
            "code": "variables.retries = 99;\nitems = [{ json: { n: variables.retries } }];",
        },
        variables={"retries": 3},
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 99}]
    assert ctx.variable_updates == {}
    assert ctx.variables() == {"retries": 3}


@needs_deno
async def test_javascript_binds_empty_variables_when_the_flow_declares_none() -> None:
    code = "items = [{ json: { n: Object.keys(variables).length } }];"
    outputs = await CodeNode().execute(_ctx(code))
    assert [item.json_ for item in outputs["main"]] == [{"n": 0}]


async def _js_failure(code: str) -> tuple[int | None, str]:
    """The line a failed JavaScript step reports, and everything it sent back
    as text — for the no-path assertions."""
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:x", kind="code"),
        {"language": "javascript", "code": code, "items": [], "inputs": {}},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(),
    )
    assert result.ok is False
    output = result.output or {}
    return output.get("error_line"), f"{result.error} {output}"


@needs_deno
async def test_javascript_reports_body_line_one_as_line_one() -> None:
    """Pins the launcher's `BODY_OFFSET` against the Deno this worker ships:
    V8 reports an AsyncFunction body's line N as N + 2. If Deno ever changes
    that preamble this fails here, rather than every marker landing two lines
    off in the editor."""
    line, _ = await _js_failure("throw new Error('first line');")
    assert line == 1


@needs_deno
async def test_javascript_innermost_line_of_the_authors_code_wins() -> None:
    code = "const a = 1;\nfunction f() {\n  throw new Error('boom');\n}\nf();"
    line, _ = await _js_failure(code)
    assert line == 3


@needs_deno
async def test_javascript_syntax_error_reports_no_line() -> None:
    # The body never compiled, so V8 gives no frame inside it — no number is
    # better than a guessed one.
    line, _ = await _js_failure("let = = 2;")
    assert line is None


@needs_deno
async def test_javascript_line_names_no_path() -> None:
    # The whitelist is the boundary: only frames of the author's own function
    # count, so the launcher's file and the workdir never leave the sandbox.
    line, text = await _js_failure("null.x;")
    assert line == 1
    assert "_tamtree_launcher" not in text
    assert "file://" not in text
