"""MO4: each role loads what its own work needs, and nothing it cannot use.

Every role replays its real boot path in a fresh interpreter through
`scripts/mem_probe.py` (the app lifespan for api and webhook; the runtime
context and activity list for each worker namespace), and each module a role
must not load is one test. A module still expected there until a later task
lands is `xfail(strict=True)` naming that task, so the row turns green when the
work does, and fails if a later change brings the module back.

`fastapi`/`starlette` are deliberately on no worker's list: litellm imports
them itself (`litellm/integrations/custom_guardrail.py`), and the workers need
litellm. Nor are `mcp.server`/`uvicorn`, a finding of MO7: the `mcp` package's
own `__init__` imports `mcp.server` (and through FastMCP, uvicorn), so the MCP
*client* the crew tools use brings them. That is ~10 MB over litellm, not
worth deferring the client for. What MO7 removed is ours: `/v1` and auth.
"""

import functools
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

_PROBE = Path(__file__).resolve().parents[3] / "scripts" / "mem_probe.py"


def _pending(task: str) -> pytest.MarkDecorator:
    return pytest.mark.xfail(strict=True, reason=f"still loaded until {task} lands")


_API = ["alembic", "mako", "boto3", "psycopg"]
_WORKER = ["alembic", "mako", "boto3", "tamtree_server.v1", "tamtree_server.auth"]

#: (role, module that must not load, the task that removes it or None if gone).
_BUDGET: list[tuple[str, str, str | None]] = [
    *[("api", module, None) for module in _API],
    ("api", "tamtree_engine.activities", "MO10"),
    *[("webhook", module, None) for module in _API],
    ("webhook", "tamtree_engine.activities", "MO8/MO10"),
    ("webhook", "litellm", "MO8"),
    ("webhook", "openai", "MO8"),
    ("webhook", "mcp", "MO7/MO8"),
    ("webhook", "tamtree_server.v1", "MO7/MO8"),
    ("webhook", "tamtree_server.studio", "MO8"),
    ("webhook", "tamtree_nodes", "MO8"),
    *[(role, module, None) for role in ("worker-runs", "worker-system") for module in _WORKER],
    # The crew runner loads its harness on the first crew segment, not at boot,
    # and the system namespace runs no crew segments (MO11 keeps it that way).
    *[
        ("worker-system", module, None)
        for module in ("psycopg", "langgraph", "tamtree_ai.harness", "tamtree_ai.checkpointer")
    ],
]


@functools.cache
def _loaded(role: str) -> frozenset[str]:
    # A scratch cwd, so a developer's `.env` cannot change what boots.
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run(
            [sys.executable, str(_PROBE), role, "--json"],
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=180,
        )
    assert result.returncode == 0, result.stderr[-2000:]
    report: dict[str, Any] = json.loads(result.stdout.strip().splitlines()[-1])
    assert "stopped early" not in report["status"], report["status"]
    return frozenset(report["loaded"])


@pytest.mark.parametrize(
    ("role", "module"),
    [
        pytest.param(role, module, id=f"{role}-{module}", marks=[_pending(task)] if task else [])
        for role, module, task in _BUDGET
    ],
)
def test_role_does_not_load(role: str, module: str) -> None:
    assert module not in _loaded(role)


@pytest.mark.parametrize("role", ["api", "webhook", "worker-runs", "worker-system"])
def test_the_probe_reaches_the_role_itself(role: str) -> None:
    """Guards the guard: a probe that died at its first import would pass every
    row above. Each role must at least have loaded its own entry point."""
    expected = "tamtree_server.app" if role in ("api", "webhook") else "tamtree_engine.temporal"
    assert expected in _loaded(role)
