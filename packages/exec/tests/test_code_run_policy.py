"""CE15 `code_run`: the static pre-check, the launcher's opt-in restrictions,
and the containment drills from the plan.

The drills run the real launcher through `run_code` with the import allowlist
on, the way the driver runs `code_run`. Python can't be made safe by
inspection, so the pre-check cases prove it gives readable refusals; the
sandbox cases prove what holds when it is bypassed.
"""

from __future__ import annotations

import sys

import pytest
from tamtree_exec.code_execution import ExecLimits, run_code
from tamtree_exec.code_run_policy import ALLOWED_IMPORTS, MAX_CODE_BYTES, check_code

pytestmark = pytest.mark.code_security


async def _code_run(code: str, data: object = None, timeout_s: int = 15):  # type: ignore[no-untyped-def]
    return await run_code(
        code=code,
        language="python",
        items=[],
        inputs={"data": data},
        limits=ExecLimits(timeout_s=timeout_s, memory_mb=256),
        import_allowlist=ALLOWED_IMPORTS,
        return_result=True,
    )


# -- the static pre-check --------------------------------------------------------


def test_ordinary_analysis_passes_the_pre_check() -> None:
    code = (
        "import csv, json, statistics\n"
        "from collections import Counter\n"
        "rows = [r for r in data]\n"
        "result = {'mean': statistics.mean(rows), 'n': len(rows)}\n"
        "print(getattr(result, 'keys'))"
    )
    assert check_code(code) is None


@pytest.mark.parametrize(
    ("code", "said"),
    [
        pytest.param("import os", "`import os` isn't allowed", id="os"),
        pytest.param("import sys", "`import sys`", id="sys"),
        pytest.param("import subprocess", "`import subprocess`", id="subprocess"),
        pytest.param("import socket", "`import socket`", id="socket"),
        pytest.param("import ctypes", "`import ctypes`", id="ctypes"),
        pytest.param("import importlib", "`import importlib`", id="importlib"),
        pytest.param("import pickle", "`import pickle`", id="pickle"),
        pytest.param("from shutil import rmtree", "`import shutil`", id="from-import"),
        pytest.param("import os.path", "`import os.path`", id="submodule"),
        pytest.param("from . import x", "Relative imports", id="relative"),
        pytest.param("eval('1')", "`eval()`", id="eval"),
        pytest.param("exec('x=1')", "`exec()`", id="exec"),
        pytest.param("compile('1','','eval')", "`compile()`", id="compile"),
        pytest.param("__import__('os')", "`__import__()`", id="__import__"),
        pytest.param("globals()", "`globals()`", id="globals"),
        pytest.param("x = ().__class__", "`__class__`", id="dunder-attr"),
        pytest.param("x = __builtins__", "`__builtins__`", id="dunder-name"),
        pytest.param("getattr(object, '__subclasses__')", "`__subclasses__`", id="getattr-dunder"),
        pytest.param("getattr(object, '__' + 'class__')", "plain string", id="getattr-computed"),
        pytest.param("def f(:\n  pass", "SyntaxError on line 1", id="syntax"),
        pytest.param("   ", "needs some code", id="empty"),
    ],
)
def test_the_pre_check_refuses_with_a_sentence(code: str, said: str) -> None:
    refusal = check_code(code)
    assert refusal is not None
    assert said in refusal


def test_oversized_code_is_refused() -> None:
    assert "20 KB" in (check_code("x = 1\n" * (MAX_CODE_BYTES // 6 + 1)) or "")


def test_the_allowlist_is_d6() -> None:
    assert "pandas" not in ALLOWED_IMPORTS
    assert "numpy" not in ALLOWED_IMPORTS
    assert {"json", "csv", "statistics", "decimal", "zoneinfo"} <= ALLOWED_IMPORTS


# -- the launcher's opt-ins --------------------------------------------------------


async def test_result_and_output_come_back_and_data_is_bound() -> None:
    run = await _code_run(
        "import statistics\nprint('rows', len(data))\nresult = statistics.mean(data)",
        data=[1, 2, 3, 4],
    )
    assert run.ok, run.error
    assert run.raw["result"] == 2.5
    assert run.logs == ["rows 4"]


async def test_a_result_that_is_not_json_becomes_text() -> None:
    run = await _code_run("import decimal\nresult = {'total': decimal.Decimal('1.10')}")
    assert run.ok, run.error
    assert run.raw["result"] == {"total": "1.10"}


async def test_a_code_step_never_returns_result() -> None:
    """Off by default: a Code step's own `result` variable is not read, so it
    never has to be JSON."""
    run = await run_code(
        code="result = object()",
        language="python",
        items=[],
        limits=ExecLimits(timeout_s=15),
    )
    assert run.ok, run.error
    assert "result" not in run.raw


@pytest.mark.parametrize(
    "code",
    [
        pytest.param("x = __import__('os')", id="__import__"),
        pytest.param("import os", id="os"),
        pytest.param("from subprocess import run", id="subprocess"),
    ],
)
async def test_a_dynamic_import_the_pre_check_missed_is_refused_at_run_time(code: str) -> None:
    run = await _code_run(code)
    assert not run.ok
    assert "code_run can't import" in (run.error or "")


@pytest.mark.parametrize("name", ["eval", "exec", "compile", "globals", "vars", "breakpoint"])
async def test_code_building_builtins_are_absent_at_run_time(name: str) -> None:
    run = await _code_run(f"{name}")
    assert not run.ok
    assert "NameError" in (run.error or "")


async def test_the_restrictions_are_python_only() -> None:
    run = await run_code(
        code="console.log(1)",
        language="javascript",
        items=[],
        limits=ExecLimits(timeout_s=15),
        import_allowlist=ALLOWED_IMPORTS,
    )
    assert not run.ok
    assert run.error == "code_run runs Python only"


# -- containment drills (SEC-D1 underneath) ------------------------------------------


async def test_a_cpu_spin_is_killed_at_the_timeout() -> None:
    run = await _code_run("while True:\n    pass", timeout_s=2)
    assert not run.ok
    assert "timed out after 2s" in (run.error or "")


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is Linux-only (SEC-D1)")
async def test_a_memory_blow_up_is_stopped() -> None:
    run = await _code_run("x = bytearray(1024 * 1024 * 1024)")
    assert not run.ok
    assert "MemoryError" in (run.error or "") or "exit status" in (run.error or "")


async def test_reading_the_environment_file_is_refused() -> None:
    run = await _code_run("result = open('/proc/self/environ').read()")
    assert not run.ok
    assert "own folder" in (run.error or "")


async def test_writing_outside_the_folder_is_refused() -> None:
    run = await _code_run("open('/tmp/tamtree-code-run-escape', 'w').write('x')")
    assert not run.ok
    assert "own folder" in (run.error or "")


async def test_a_large_file_write_is_capped() -> None:
    run = await _code_run("open('big.bin', 'wb').write(b'x' * (65 * 1024 * 1024))")
    assert not run.ok


async def test_an_stdout_flood_is_capped_not_returned_whole() -> None:
    run = await _code_run("for i in range(100_000):\n    print('line', i)")
    assert run.ok, run.error
    assert run.logs[0].startswith("… earlier log output was truncated")
    assert len(run.logs) <= 201
