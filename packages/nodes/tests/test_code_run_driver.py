"""CE15: the subprocess driver's `code_run` branch — scratch files staged in,
`./out/` read back, the caps on both, and the refusals the driver owns."""

from __future__ import annotations

from typing import Any

import pytest
import tamtree_nodes.code as code_module
from tamtree_nodes.code import CODE_RUN_MAX_OUT_FILES, SubprocessToolRuntime
from tamtree_plugin_sdk import ToolLimits, ToolResult, ToolSpec

pytestmark = pytest.mark.code_security

_SPEC = ToolSpec(id="code_run", kind="code", entrypoint="code_run")
_LIMITS = ToolLimits(network="off", timeout_s=15, memory_mb=256)


async def _run(code: str, **extra: Any) -> ToolResult:
    files = extra.pop("files", {})
    return await SubprocessToolRuntime().execute(
        _SPEC,
        {"code": code, "language": "python", "code_run": {"files": files}, **extra},
        workspace_id="ws",
        idempotency_key=None,
        limits=_LIMITS,
    )


async def test_a_scratch_file_round_trips() -> None:
    result = await _run(
        "import csv, json\n"
        "rows = list(csv.DictReader(open('notes/orders.csv')))\n"
        "result = sum(int(r['qty']) for r in rows)\n"
        "with open('out/total.json', 'w') as f:\n"
        "    json.dump({'total': result}, f)\n"
        "print(len(rows), 'rows')",
        files={"notes/orders.csv": "id,qty\n1,3\n2,4\n"},
    )
    assert result.ok, result.error
    assert result.output == {
        "logs": ["2 rows"],
        "result": 7,
        "files_written": {"total.json": '{"total": 7}'},
    }


async def test_data_is_bound() -> None:
    result = await _run("result = sorted(data)", data=[3, 1, 2])
    assert result.ok, result.error
    assert result.output is not None
    assert result.output["result"] == [1, 2, 3]


async def test_too_many_out_files_is_an_error_not_a_cut() -> None:
    result = await _run(
        f"for i in range({CODE_RUN_MAX_OUT_FILES + 1}):\n    open(f'out/{{i}}.txt', 'w').write('x')"
    )
    assert not result.ok
    assert f"at most {CODE_RUN_MAX_OUT_FILES} files" in (result.error or "")


async def test_a_failure_keeps_what_the_code_printed() -> None:
    result = await _run("print('before')\nraise ValueError('nope')")
    assert not result.ok
    assert "ValueError: nope" in (result.error or "")
    assert result.output is not None
    assert result.output["logs"] == ["before"]
    assert result.output["error_line"] == 2


async def test_packages_are_refused() -> None:
    result = await _run("result = 1", package_set_hash="abc")
    assert not result.ok
    assert result.error == "code_run can't use packages or binaries"


async def test_no_network_namespace_refuses_when_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(code_module, "netns_isolation_available", lambda: False)
    result = await _run("result = 1", require_netns=True)
    assert not result.ok
    assert "network isolation" in (result.error or "")


async def test_hosted_profile_runs_code_run(monkeypatch: pytest.MonkeyPatch) -> None:
    # Code execution is built in: the hosted profile runs it in the sandbox too.
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    result = await _run("result = 1")
    assert result.ok
