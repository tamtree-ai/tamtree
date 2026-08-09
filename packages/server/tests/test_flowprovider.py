"""`PostgresFlowProvider` id handling (§6.14).

No database here on purpose: the behavior under test is that a malformed
`flow_id` is rejected *before* any SQL is issued, so the fixture is an engine
that fails the test if it is touched at all.
"""

from typing import Any, cast

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.flowprovider import PostgresFlowProvider, _as_flow_uuid

FLOW_ID = "6f1b2c3d-4e5f-4a6b-8c9d-0e1f2a3b4c5d"


class _ExplodingEngine:
    """Stands in for `AsyncEngine`; any use of it is the failure."""

    def begin(self) -> Any:
        raise AssertionError("flow_id should have been rejected before any SQL")


def _provider() -> PostgresFlowProvider:
    return PostgresFlowProvider(cast(AsyncEngine, _ExplodingEngine()))


@pytest.mark.parametrize(
    "raw",
    [
        FLOW_ID,
        FLOW_ID.upper(),
        f"  {FLOW_ID}  ",
        FLOW_ID.replace("-", ""),
    ],
)
def test_as_flow_uuid_canonicalizes_every_accepted_spelling(raw: str) -> None:
    assert _as_flow_uuid(raw) == FLOW_ID


@pytest.mark.parametrize(
    "raw",
    [
        "SHP-006",  # the motivating hallucination: a shipment id, not a flow
        "the delivery exception pipeline",
        "",
        "   ",
        FLOW_ID[:-1],
    ],
)
def test_as_flow_uuid_rejects_non_uuids(raw: str) -> None:
    assert _as_flow_uuid(raw) is None


async def test_resolve_published_soft_fails_on_a_non_uuid() -> None:
    """None, not a raised `DataError`.

    `prepare_pipeline_call` turns None into a `PipelineCallPlan(error=...)`
    the crew hands back to the agent — an unresolvable flow must never be
    what fails the run (§6.4 activity contract).
    """
    assert await _provider().resolve_published("ws-1", "SHP-006") is None


async def test_load_raises_lookup_error_on_a_non_uuid() -> None:
    """`load`'s existing contract for "no such flow" is `LookupError`; a
    malformed id resolves to the same miss rather than a driver error."""
    with pytest.raises(LookupError, match="SHP-006"):
        await _provider().load("ws-1", "SHP-006", 1)


async def test_a_well_formed_id_still_reaches_the_database() -> None:
    """The guard must not swallow real ids — a canonical UUID goes through to
    SQL, which is what the exploding engine reports."""
    with pytest.raises(AssertionError, match="before any SQL"):
        await _provider().resolve_published("ws-1", FLOW_ID)
