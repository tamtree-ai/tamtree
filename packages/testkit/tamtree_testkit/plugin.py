"""pytest plugin: the `tamtree_instance` fixture.

Registered via the `pytest11` entry point, so installing `tamtree-testkit` makes
the fixture available with no `pytest_plugins` wiring. It hands back a lightweight
runner object — `tamtree_instance.run_flow(...)` — for tests that prefer fixture
injection over importing `run_flow` directly. Each `run_flow` call still spins its
own ephemeral engine, so there is one runner path, not two.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from tamtree_testkit.runner import RunResult

# The runner is imported inside the call, not here. pytest loads this module
# through the entry point before pytest-cov starts, so a top-level import would
# pull in tamtree_kernel unmeasured and sink every package's coverage floor.


class TamtreeInstance:
    """An engine you can run flows on (the ephemeral in-memory runner)."""

    def run_flow(self, source: Any, *, model: Any | None = None) -> RunResult:
        from tamtree_testkit.runner import run_flow

        return run_flow(source, model=model)


@pytest.fixture
def tamtree_instance() -> TamtreeInstance:
    """A Tamtree engine for the test: `tamtree_instance.run_flow(path, model=...)`
    returns a typed `RunResult` to assert on. DB-less and API-key-free."""
    return TamtreeInstance()
