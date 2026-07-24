"""Testkit tests for the support-triage workflow (DP-C / C6).

`run_flow` executes a compiled pipeline on an ephemeral in-memory engine — no
Postgres, no Redis, no API keys — so these run anywhere, including CI. The custom
`support.sentiment` node must be installed (`pip install -e ../plugin`) for the
engine to discover it and for `nodes.sentiment` to resolve at compile time.

The triage *crew* is exercised by the live journey (crews need a conversation +
threads, which the DB-less runner does not model); here we prove the intake
pipeline and its sentiment node run for real.
"""

from pathlib import Path

import pytest

pytest.importorskip("tamtree_testkit")

from tamtree_authoring import Pipeline, node, nodes
from tamtree_testkit import run_flow

DIST = Path(__file__).resolve().parents[1] / "dist" / "flows" / "intake.yaml"


def test_committed_intake_pipeline_runs() -> None:
    """The committed artifact runs end-to-end and the sentiment node tags the
    item (an empty trigger payload classifies as neutral)."""
    result = run_flow(str(DIST))
    assert result.ok, result.error
    items = result.output("sentiment")
    assert items and items[0]["json"]["sentiment"] == "neutral"


def test_sentiment_node_classifies_a_negative_ticket() -> None:
    """Drive the sentiment node under the real engine with a controlled ticket
    body (a `set` node stands in for the trigger payload the runner can't seed)."""
    pipeline = Pipeline("intake-test")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    inject = pipeline.add(nodes.set(fields={"body": "This is broken, I want a refund now"}))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> inject >> classify

    result = run_flow(pipeline.compile())
    assert result.ok, result.error
    items = result.output("sentiment")
    assert items and items[0]["json"]["sentiment"] == "negative"
    assert items[0]["json"]["sentiment_score"] < 0
