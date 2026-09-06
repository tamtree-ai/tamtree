"""P4.1/P4.9 pricing math: tokens → USD against a `model_pricing` row (§10.2).

Money is `Decimal` end to end — the numeric columns round-trip exactly and step
costs sum without float drift when they roll up to the run. Lives in the sdk
(not `packages/ai`) because the engine's ledger writes (§10.1 "SDK ledger
contract") price steps without importing the AI layer.

`resolve_cost` is the one resolution ladder (T5): a provider's own **billed**
figure beats the operator's **listed** rate, which beats a public **catalog**
rate, and a model that none of those can price is **unpriced** — `None`, never
a zero. The distinction is the whole point: a zero that means "free" and a zero
that means "we could not price this" are indistinguishable in a sum, which is
how 464,710 real tokens came to be billed at $0.000000.
"""

import os
from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

__all__ = [
    "CATALOG_PIN_ENV",
    "COST_SOURCES",
    "CostSource",
    "PriceRow",
    "catalog_keys",
    "pin_catalog",
    "resolve_cost",
    "step_cost_usd",
    "weakest_source",
]

#: litellm reads this at **import time**: with it set, the cost map is the one
#: bundled in the installed wheel; without it, litellm fetches the map from the
#: network the first time it is imported.
CATALOG_PIN_ENV = "LITELLM_LOCAL_MODEL_COST_MAP"


def pin_catalog() -> None:
    """T16: pin the catalog rung to the map that shipped with the install.

    A network fetch at import turns *every* worker start into a call to a third
    party: it is a startup dependency for a number that is an estimate anyway
    (the `catalog` rung, by definition not the provider's bill), and when the
    fetch is slow or blocked the worker pays for it before it can run anything.

    The cost is staleness — a pinned map only moves when the wheel does. That
    is the half of the trade this deployment answers elsewhere: `tamtree
    pricing refresh` writes today's catalog rates into `model_pricing` as
    `catalog`-sourced rows, so the effective book is inspectable in the UI and
    refreshable without a release. See `docs/ops/costs.md`.

    `setdefault`, so an operator who wants the fetch can still ask for it by
    setting the variable to anything else. Must run **before** litellm is
    imported anywhere in the process, which is why `tamtree_ai/__init__` calls
    it and why this module — the one that reaches for the catalog — does too.
    """
    os.environ.setdefault(CATALOG_PIN_ENV, "True")


pin_catalog()

_PER = Decimal(1000)
_CENT_MICRO = Decimal("0.000001")  # numeric(12,6) — the legacy column scale
# T8 widens the money columns to numeric(18,10); `resolve_cost` already
# quantizes to that scale so a sub-micro-dollar call survives the round trip.
_SCALE = Decimal("0.0000000001")

type CostSource = Literal["billed", "listed", "catalog", "free", "unpriced"]

#: The ladder `resolve_cost` walks, strongest first.
COST_SOURCES: tuple[CostSource, ...] = ("billed", "listed", "free", "catalog", "unpriced")

#: How much a source is to be *trusted*, most first — which is not the ladder
#: order. `free` is an exact zero, so it belongs beside `billed` here even
#: though `listed` outranks it when both could price the same call. A step that
#: mixes sources reports the weakest one it contains (T7), so a step which
#: priced four calls exactly and one not at all is never presented as exact.
_WEAKNESS: tuple[CostSource, ...] = ("billed", "free", "listed", "catalog", "unpriced")

#: A `model_pricing` row: `{"input_per_1k": Decimal, "output_per_1k": Decimal}`.
type PriceRow = Mapping[str, Decimal]

#: Providers that never bill. `fake` is the dev provider; `ollama` is local.
_FREE_PROVIDERS = frozenset({"fake", "ollama"})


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


def resolve_cost(
    *,
    tokens_in: int,
    tokens_out: int,
    provider: str,
    model: str,
    billed_usd: Decimal | None = None,
    listed: PriceRow | None = None,
    listed_source: CostSource = "listed",
    is_local: bool = False,
) -> tuple[Decimal | None, CostSource]:
    """Price one model call, returning `(cost, source)`.

    The ladder, strongest first:

    1. **`billed`** — the provider told us what it charged. Returned unchanged,
       with no arithmetic done to it: it already carries caching, BYOK and
       routing discounts (measured 1.8x cheaper than list on this workspace's
       own data, `01-findings.md` C4).
    2. **`listed`** — a `model_pricing` row. This is where an operator's
       negotiated rate lives, so it wins everywhere a billed figure does not
       exist — which is exactly the direct-vendor case where such rates apply.

       `listed_source` is what the row *is*, not where it was found (T16). A
       scheduled refresh writes public catalog rates into the same table so the
       effective book is one inspectable place; those rows are still estimates
       and must price at `catalog`, or `cost_bands` would count them as exact
       and the estimate would be laundered into a precise-looking figure.
       Defaults to `listed`, so a caller with no notion of row provenance —
       every test fake, and every seam written before T16 — keeps the old
       meaning, which is the right one for a rate a person typed.
    3. **`free`** — the `fake` dev provider, `ollama`, or a profile pointed at a
       local `base_url`. Exactly zero, and labelled so.
    4. **`catalog`** — litellm's public price map.
    5. **`unpriced`** — `(None, "unpriced")`. **Never** `Decimal(0)`: a NULL
       sums to nothing and can be counted, a zero cannot be told from free.

    `free` is checked before `catalog` — a deviation from `02-fix-plan.md` T5,
    which ordered them the other way. litellm carries a zero row for `ollama/*`
    but knows nothing of `fake`, so the plan's order would have labelled two
    local providers differently for the same zero. `listed` still outranks
    `free`, so an operator who prices their self-hosted capacity gets that.
    """
    if tokens_in < 0 or tokens_out < 0:
        raise ValueError("token counts cannot be negative")

    if billed_usd is not None:
        return _quantize(billed_usd), "billed"

    if listed is not None:
        return (
            _from_rates(tokens_in, tokens_out, listed["input_per_1k"], listed["output_per_1k"]),
            listed_source,
        )

    if is_local or provider in _FREE_PROVIDERS:
        return Decimal(0), "free"

    catalog = _catalog_cost(tokens_in, tokens_out, provider, model)
    if catalog is not None:
        return catalog, "catalog"

    return None, "unpriced"


def weakest_source(sources: "list[CostSource] | tuple[CostSource, ...]") -> CostSource:
    """The weakest source in a step (T7). Empty means nothing was priced."""
    if not sources:
        return "unpriced"
    return max(sources, key=_WEAKNESS.index)


def _quantize(cost: Decimal) -> Decimal:
    return cost.quantize(_SCALE, rounding=ROUND_HALF_UP)


def _from_rates(
    tokens_in: int, tokens_out: int, input_per_1k: Decimal, output_per_1k: Decimal
) -> Decimal:
    cost = (Decimal(tokens_in) * input_per_1k + Decimal(tokens_out) * output_per_1k) / _PER
    return _quantize(cost)


def _catalog_cost(tokens_in: int, tokens_out: int, provider: str, model: str) -> Decimal | None:
    """litellm's public price map, tried under the key shapes its map uses.

    litellm is not an sdk dependency — it arrives with `packages/ai` and is
    always present in a worker, so the import is lazy and a missing one simply
    means this rung of the ladder does not exist.
    """
    try:
        from litellm import cost_per_token
    except ImportError:  # pragma: no cover - litellm ships with packages/ai
        return None

    for key in catalog_keys(provider, model):
        try:
            prompt_cost, completion_cost = cost_per_token(
                model=key, prompt_tokens=tokens_in, completion_tokens=tokens_out
            )
        except Exception:
            # litellm raises for an unmapped model, and its exception types are
            # not part of its public surface. Any failure means "not this key".
            continue
        return _quantize(Decimal(str(prompt_cost)) + Decimal(str(completion_cost)))
    return None


def catalog_keys(provider: str, model: str) -> list[str]:
    """`provider/model` → `model` → the part of `model` after its own prefix.

    The last shape is what an OpenRouter model needs: it arrives already
    namespaced (`anthropic/claude-sonnet-4.5`), so the vendor's own key is the
    tail. `01-findings.md`'s matrix shows this sequence covers every tested
    shape for Anthropic, OpenAI, Bedrock and Ollama, and 3 of 4 for OpenRouter.
    """
    candidates = [f"{provider}/{model}" if provider else model, model]
    if "/" in model:
        candidates.append(model.split("/", 1)[1])
    keys: list[str] = []
    for candidate in candidates:
        if candidate and candidate not in keys:
            keys.append(candidate)
    return keys
