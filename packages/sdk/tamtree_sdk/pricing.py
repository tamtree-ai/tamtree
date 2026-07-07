"""P4.1/P4.9 pricing math: tokens → USD against a `model_pricing` row (§10.2).

Money is `Decimal` end to end — the numeric(12,6) columns round-trip exactly
and step costs sum without float drift when they roll up to the run. Lives in
the sdk (not `packages/ai`) because the engine's ledger writes (§10.1 "SDK
ledger contract") price steps without importing the AI layer.
"""

from decimal import ROUND_HALF_UP, Decimal

__all__ = ["step_cost_usd"]

_PER = Decimal(1000)
_CENT_MICRO = Decimal("0.000001")  # numeric(12,6) — the run_steps.cost_usd scale


def step_cost_usd(
    tokens_in: int,
    tokens_out: int,
    *,
    input_per_1k: Decimal,
    output_per_1k: Decimal,
) -> Decimal:
    """Cost of one step, quantized to the 6-decimal column scale."""
    if tokens_in < 0 or tokens_out < 0:
        raise ValueError("token counts cannot be negative")
    cost = (Decimal(tokens_in) * input_per_1k + Decimal(tokens_out) * output_per_1k) / _PER
    return cost.quantize(_CENT_MICRO, rounding=ROUND_HALF_UP)
