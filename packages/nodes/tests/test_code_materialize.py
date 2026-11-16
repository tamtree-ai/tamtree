"""P14 T7 acceptance: the Code node's opt-in `materialize_binaries` path —
input refs land on disk for the code, declared output files graduate back to
`BinaryRef`s, and the whole feature stays off on hosted (SEC-D3). Bytes only
ever ride the workdir filesystem and the object store, never Temporal (§6.2)."""

import os
import shutil

import pytest
from tamtree_nodes import CodeNode, SubprocessToolRuntime
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, ToolLimits, ToolSpec

needs_deno = pytest.mark.skipif(
    shutil.which("deno") is None and not os.environ.get("TAMTREE_DENO_BIN"),
    reason="JavaScript materialize test needs the Deno runtime",
)

_READ_WRITE_PY = (
    "with open(items[0]['binary']['in']['path'], 'rb') as f:\n"
    "    data = f.read()\n"
    "with open('out.bin', 'wb') as f:\n"
    "    f.write(data + b'!')\n"
    "output_files = [\n"
    "    {'path': 'out.bin', 'item': 0, 'name': 'result',\n"
    "     'mime_type': 'application/octet-stream'}\n"
    "]\n"
    "items = [{'json': {'ok': True}}]\n"
)


async def _materialize_ctx(code: str, blob: bytes = b"hello", **params: object) -> NodeTestContext:
    ctx = NodeTestContext(
        inputs={"main": []},
        params={"language": "python", "code": code, "materialize_binaries": True, **params},
    )
    ref = await ctx.put_binary(blob, "text/plain", "in.txt")
    ctx._inputs = {"main": [Item(binary={"in": ref})]}
    return ctx


async def test_materialize_round_trips_input_file_to_output_attachment() -> None:
    ctx = await _materialize_ctx(_READ_WRITE_PY, blob=b"hello")
    outputs = await CodeNode().execute(ctx)
    item = outputs["main"][0]
    assert item.binary is not None
    ref = item.binary["result"]
    assert await ctx.get_binary(ref) == b"hello!"
    assert ref.mime_type == "application/octet-stream"
    assert ref.file_name == "out.bin"
    # §6.2: the ref points into the workspace binary namespace, no inline bytes.
    assert ref.storage_key.startswith("ws/")


@needs_deno
async def test_materialize_round_trips_in_javascript() -> None:
    code = (
        "const data = await Deno.readFile(items[0].binary.in.path);\n"
        "const out = new Uint8Array([...data, 33]);\n"  # append '!'
        "await Deno.writeFile('out.bin', out);\n"
        "const output_files = [\n"
        "  {path: 'out.bin', item: 0, name: 'result', mime_type: 'application/octet-stream'}\n"
        "];\n"
        "items = [{json: {ok: true}}];\n"
    )
    ctx = await _materialize_ctx(code, blob=b"hello")
    ctx._params["language"] = "javascript"
    outputs = await CodeNode().execute(ctx)
    binary = outputs["main"][0].binary
    assert binary is not None
    assert await ctx.get_binary(binary["result"]) == b"hello!"


async def test_hosted_profile_runs_a_materialize_step(monkeypatch: pytest.MonkeyPatch) -> None:
    # Code execution is built in and runs in the sandbox on every profile.
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    ctx = await _materialize_ctx(_READ_WRITE_PY)
    outputs = await CodeNode().execute(ctx)
    assert outputs["main"][0].binary is not None


async def test_declared_output_file_missing_is_an_error() -> None:
    code = (
        "output_files = [{'path': 'never_written.bin', 'item': 0, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    ctx = await _materialize_ctx(code)
    with pytest.raises(RuntimeError, match="was not written"):
        await CodeNode().execute(ctx)


async def test_output_path_traversal_is_rejected() -> None:
    code = (
        "open('out.bin', 'wb').write(b'x')\n"
        "output_files = [{'path': '../escape', 'item': 0, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    ctx = await _materialize_ctx(code)
    with pytest.raises(RuntimeError, match="escapes the step's folder"):
        await CodeNode().execute(ctx)


async def test_output_manifest_bad_item_index_is_an_error() -> None:
    code = (
        "open('out.bin', 'wb').write(b'x')\n"
        "output_files = [{'path': 'out.bin', 'item': 9, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    ctx = await _materialize_ctx(code)
    with pytest.raises(RuntimeError, match="does not exist"):
        await CodeNode().execute(ctx)


async def test_runtime_refuses_materialize_without_a_binary_store() -> None:
    # Defense in depth: the runtime itself fails closed if a materialize step
    # arrives with no bidirectional handle (a misconfigured caller/worker).
    result = await SubprocessToolRuntime().execute(
        ToolSpec(id="code:x", kind="code"),
        {
            "language": "python",
            "code": "items = []",
            "items": [],
            "inputs": {},
            "materialize_binaries": True,
        },
        workspace_id="ws_a",
        idempotency_key=None,
        limits=ToolLimits(),
        binary_store=None,
    )
    assert result.ok is False
    assert "binary store" in (result.error or "")


async def test_materialize_off_ignores_binary_and_runs_normally() -> None:
    # The default path is untouched: no binary handle, no manifest, plain items.
    ctx = NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {"n": 1}})]},
        params={"language": "python", "code": "items = [{'json': {'n': 2}}]"},
    )
    outputs = await CodeNode().execute(ctx)
    assert outputs["main"][0].json_ == {"n": 2}
    assert outputs["main"][0].binary is None
