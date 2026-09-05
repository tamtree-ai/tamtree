"""One writer for `usage_ledger`, and the vocabulary of node-id namespaces.

Before this module the same `INSERT … WHERE NOT EXISTS` was hand-written in
three places (`runstore.record_step`, `host_services.ledger`,
`knowledge_indexing.ledger_embedding`), and five modules that spend real money
— guardrails, evals, skill generation, the Composer, code generation — wrote
nothing at all. Guardrails run on **every** run, so that was the largest hidden
line item in the product.

Two things this file fixes that a fourth copy would not:

**`run_id` is optional here.** `host.ledger`'s `UsageEntry` requires one, which
suits a plugin ledgering inside a step and suits nothing else. Authoring spend —
generating a skill, asking the Composer, generating code — happens outside any
run, and knowledge ingest already writes `run_id IS NULL` rows for the same
reason. Forcing a synthetic run id would have made those rows joinable to a run
that does not exist.

**The node-id namespaces are declared, not improvised.** The dedupe guard is
`(run_id, node_id)`, so a namespace that collides silently drops the second
row's spend and a namespace that is accidentally unique per call defeats the
guard entirely. They are constants here so both properties are inspectable in
one place.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)

# Node-id namespaces (§10.2). Each must be stable across an at-least-once
# retry of the same logical work and distinct from every other namespace —
# that is what makes the `NOT EXISTS` guard both idempotent and non-lossy.
NS_GUARDRAIL = "guardrail"
NS_EVAL = "eval"
NS_SKILLGEN = "skillgen"
NS_COMPOSER = "composer"
NS_CODEGEN = "codegen"
NS_SCHEMA_INFER = "schema-infer"


def node_id(namespace: str, *parts: str) -> str:
    """`namespace:part:part` — the ledger's dedupe key for non-step spend."""
    return ":".join([namespace, *(str(part) for part in parts)])


async def record_usage(
    engine: AsyncEngine,
    *,
    workspace_id: str,
    node_id: str,
    provider: str = "",
    model: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: Decimal | float | None = None,
    cost_source: str | None = None,
    run_id: str | None = None,
) -> None:
    """Append one `usage_ledger` row.

    **Best-effort by contract**, like every other ledger writer in the codebase:
    a failed write is logged and swallowed. Losing a cost row must never be the
    reason a guardrail check, an eval or a generated skill fails — the user
    would lose the work over the accounting for it.

    A call with no tokens is a no-op. Callers that *made* a model call and got
    no usage back should say so in their own logs, the way `harness.py` does for
    a crew segment; a zero row here would be indistinguishable from an
    unpriced one.

    T8: `cost_usd` now defaults to `None`, not `0`. Every caller in this module's
    original five gateways ledgers tokens without pricing them, and writing a
    zero for that said "this was free" when what happened was "nobody priced
    it". `NULL` says the second, and `cost_source` names which rung of
    `tamtree_sdk.pricing.resolve_cost` a caller that *did* price it used.
    Pricing these callers through the ladder is still to do.
    """
    if not (tokens_in or tokens_out):
        return
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            await conn.execute(
                text(
                    "INSERT INTO usage_ledger (workspace_id, run_id, node_id,"
                    " provider, model, tokens_in, tokens_out, cost_usd,"
                    " cost_source)"
                    " SELECT :ws, :run_id, :node_id, :provider, :model,"
                    " :tokens_in, :tokens_out, :cost_usd, :cost_source"
                    " WHERE NOT EXISTS (SELECT 1 FROM usage_ledger"
                    # `IS NOT DISTINCT FROM`, not `=`: these rows carry a NULL
                    # `run_id` whenever the spend happened outside a run, and
                    # `NULL = NULL` is NULL — with `=` the guard would always
                    # pass and stop deduplicating for exactly those rows.
                    " WHERE run_id IS NOT DISTINCT FROM :run_id"
                    " AND node_id = :node_id AND workspace_id = :ws)"
                ),
                {
                    "ws": workspace_id,
                    "run_id": run_id,
                    "node_id": node_id,
                    "provider": provider,
                    "model": model,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                    "cost_usd": cost_usd,
                    "cost_source": cost_source,
                },
            )
    except Exception as exc:  # never fail a caller over a cost row
        logger.warning("usage_ledger write failed for %s: %s", node_id, exc)
