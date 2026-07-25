"""Tamtree test harness (DP-C / C6).

Public API for asserting on a flow's behavior with **no API keys and no running
stack** — the same NodeTestKit idea from D2, revived:

    from tamtree_testkit import fake_model, run_flow

    def test_greeting():
        result = run_flow("dist/flows/greet.yaml")
        assert result.ok
        assert result.output("set")[0]["greeting"] == "hi"

`run_flow` executes a compiled §17.10 pipeline on an ephemeral, in-memory Temporal
engine; `fake_model` scripts a chat model for any agent nodes so the run is
deterministic and free. The `tamtree_instance` pytest fixture (installed as a
plugin) hands back the same runner as an object.
"""

from tamtree_testkit.models import fake_model
from tamtree_testkit.runner import RunResult, run_flow

__all__ = ["RunResult", "fake_model", "run_flow"]
