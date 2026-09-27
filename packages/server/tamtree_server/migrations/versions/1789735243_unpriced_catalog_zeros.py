"""Re-label the catalog zeros the Router poisoning wrote as `unpriced`.

Between 2026-09-10 and 2026-09-14 every priced row this deployment wrote read
`$0.0000000000` with `cost_source = 'catalog'`. The cause is fixed above this
migration: building a LiteLLM `Router` registered each routed model into the
process-global `litellm.model_cost` at zero rates, and the catalog rung read
that map, so it answered zero for models it had previously admitted it could
not price.

The rows it left behind are not merely wrong, they are wrong in the one way
T8's vocabulary exists to prevent. `catalog` means *estimated spend*:
`cost_bands` counts it, `budgets.unpriced_block_count` cannot see it, and
`formatUsd` prints **free** over it. `unpriced` means *we could not price
this* — countable, visible to the budget gate, and rendered as a gap. The
tokens were real; the price was never known. So the rows are relabelled to say
that, which is the honest reading of what happened.

**Not re-priced.** Re-running the fixed ladder over the stored
`(provider, model, tokens_in, tokens_out)` would be arithmetic rather than
fabrication, and it was considered. It is not done here because a catalog rate
applied weeks late is still an estimate, and writing one now would move every
budget already evaluated over that window — turning a visible gap into an
invisible number nobody chose. An operator who wants those figures can run
`tamtree pricing refresh` and re-price deliberately.

**No sum moves.** The relabelled rows all carry exactly zero, so
`runs.total_cost_usd` — the sum over `run_steps.cost_usd` — is unchanged by
construction whether the zero is read as `0` or as `NULL`. This migration
therefore touches no `runs` row: the label moves, the money does not.

The predicate is narrow on purpose. `cost_source = 'catalog' AND cost_usd = 0`
with at least one token is a state that can no longer be produced: a zero-rate
entry is not admitted to the pricing snapshot at all, and a genuinely free
provider is answered one rung higher as `free`. Rows written before the cost
vocabulary shipped (`cost_source IS NULL`, 2026-08-12 → 2026-09-05) are a
different and older gap, and are left alone.
"""

from alembic import op

revision = "1789735243"
down_revision = "1789600000"
branch_labels = None
depends_on = None

#: The poisoned shape, in both tables that carry it. A row with no tokens at
#: all is not evidence of an unpriced call — `record_step` does not ledger one
#: — so the token guard keeps this off anything that merely defaulted to zero.
_POISONED = "cost_source = 'catalog' AND cost_usd = 0 AND (tokens_in > 0 OR tokens_out > 0)"


def upgrade() -> None:
    op.execute(
        f"UPDATE usage_ledger SET cost_usd = NULL, cost_source = 'unpriced' WHERE {_POISONED}"
    )
    op.execute(f"UPDATE run_steps SET cost_usd = NULL, cost_source = 'unpriced' WHERE {_POISONED}")


def downgrade() -> None:
    """Deliberately a no-op.

    There is no honest inverse. After the upgrade, a row this migration
    relabelled is indistinguishable from one that was *correctly* unpriced —
    same `cost_source`, same NULL cost, same tokens — so the obvious reversal
    (`unpriced` with a NULL cost back to a `catalog` zero) would not restore a
    state, it would reintroduce the defect's data and spread it to rows that
    never had it. Rows only ever lost a claim that was untrue; nothing that was
    known was discarded, so there is nothing to give back.
    """
