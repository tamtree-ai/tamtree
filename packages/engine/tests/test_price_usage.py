"""T7: a step is priced record by record, not token-total by one rate.

The old `_price_usage` summed a step's tokens and priced the total once against
whichever `(provider, model)` happened to be reported last. Three things were
wrong with that and each has a test here: a billed cost cannot be multiplied, a
step is not necessarily one model, and a step that could not price everything
must not present its partial total as the bill.
"""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast

import pytest
from tamtree_engine.activities.pipeline import PipelineActivities

SONNET = {"input_per_1k": Decimal("0.003"), "output_per_1k": Decimal("0.015")}


class _Models:
    """The models seam, with a price book and a call counter."""

    def __init__(self, book: dict[tuple[str, str], dict[str, Decimal]] | None = None) -> None:
        self.book = book or {}
        self.lookups: list[tuple[str, str]] = []

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        self.lookups.append((provider, model))
        return self.book.get((provider, model))


def _activities(models: _Models | None) -> PipelineActivities:
    return PipelineActivities(cast(Any, SimpleNamespace(models=models)))


def _record(
    tokens_in: int = 0,
    tokens_out: int = 0,
    *,
    provider: str = "anthropic",
    model: str = "claude-sonnet-4-5",
    cost_usd: Decimal | None = None,
) -> dict[str, Any]:
    return {
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "provider": provider,
        "model": model,
        "cost_usd": cost_usd,
    }


async def test_billed_costs_are_summed_per_record_not_multiplied() -> None:
    """Three calls, three billed figures, one sum. The old code would have
    added the *tokens* and applied one rate to them, which no billed figure
    contains."""
    models = _Models({("openrouter", "anthropic/claude-sonnet-4.5"): SONNET})
    usage = await _activities(models)._price_usage(
        [
            _record(
                100,
                10,
                provider="openrouter",
                model="anthropic/claude-sonnet-4.5",
                cost_usd=Decimal("0.001"),
            ),
            _record(
                200,
                20,
                provider="openrouter",
                model="anthropic/claude-sonnet-4.5",
                cost_usd=Decimal("0.002"),
            ),
            _record(
                300,
                30,
                provider="openrouter",
                model="anthropic/claude-sonnet-4.5",
                cost_usd=Decimal("0.004"),
            ),
        ]
    )
    assert usage.cost_usd == Decimal("0.007")
    assert usage.cost_source == "billed"
    assert (usage.tokens_in, usage.tokens_out) == (600, 60)


async def test_a_failover_step_prices_each_provider_at_its_own_rate() -> None:
    """A route can land on two providers inside one step. Pricing the token
    total against the last one charged the first turn at the wrong rate."""
    models = _Models(
        {
            ("cheap", "small"): {
                "input_per_1k": Decimal("0.001"),
                "output_per_1k": Decimal("0.001"),
            },
            ("dear", "large"): {"input_per_1k": Decimal("1"), "output_per_1k": Decimal("1")},
        }
    )
    usage = await _activities(models)._price_usage(
        [
            _record(1000, 0, provider="cheap", model="small"),
            _record(1000, 0, provider="dear", model="large"),
        ]
    )
    # 0.001 + 1.000, not 2000 tokens at whichever rate came last.
    assert usage.cost_usd == Decimal("1.001")
    assert usage.cost_source == "listed"


async def test_a_partly_priced_step_reports_what_it_knows_labelled_unpriced() -> None:
    """Mixed sources are the normal case, not an edge one. The number is real
    as far as it goes; the label is what stops it reading as the whole bill."""
    models = _Models({("anthropic", "claude-sonnet-4-5"): SONNET})
    usage = await _activities(models)._price_usage(
        [
            _record(1000, 0),
            _record(5000, 5000, provider="acme", model="acme-1"),
        ]
    )
    assert usage.cost_usd == Decimal("0.003")
    assert usage.cost_source == "unpriced"


async def test_a_step_nothing_could_price_has_no_cost_at_all() -> None:
    """`None`, never `Decimal(0)` — the distinction the whole subproject is
    about. A zero here is indistinguishable from a free call downstream."""
    usage = await _activities(_Models())._price_usage(
        [_record(464_710, 1000, provider="acme", model="acme-1")]
    )
    assert usage.cost_usd is None
    assert usage.cost_source == "unpriced"
    assert usage.tokens_in == 464_710  # the tokens are still real and still counted


async def test_a_billed_figure_beats_the_price_book_on_the_same_record() -> None:
    models = _Models(
        {("openrouter", "x"): {"input_per_1k": Decimal("1"), "output_per_1k": Decimal("1")}}
    )
    usage = await _activities(models)._price_usage(
        [_record(1000, 1000, provider="openrouter", model="x", cost_usd=Decimal("0.02"))]
    )
    assert usage.cost_usd == Decimal("0.02")
    assert usage.cost_source == "billed"


async def test_a_free_provider_is_zero_and_says_so() -> None:
    usage = await _activities(_Models())._price_usage(
        [_record(9999, 9999, provider="fake", model="fakemodel")]
    )
    assert usage.cost_usd == Decimal(0)
    assert usage.cost_source == "free"


async def test_a_call_with_no_tokens_and_no_price_is_an_unpriced_call() -> None:
    """The shape a speech/video/image generation reports when the provider's
    price lookup never answered. It used to be skipped as "no spend", which left
    no ledger row and printed `free` over run `01a0d310`'s six TTS calls."""
    usage = await _activities(_Models())._price_usage(
        [_record(0, 0, provider="openrouter", model="google/gemini-3.1-flash-tts-preview")]
    )
    assert usage.cost_usd is None
    assert usage.cost_source == "unpriced"


async def test_a_priced_model_with_no_tokens_is_not_charged_zero() -> None:
    """A per-token rate times zero tokens is not a price. With a price-book row
    for the model, the old ladder answered `$0 listed` — `free` again."""
    models = _Models({("anthropic", "claude-sonnet-4-5"): SONNET})
    usage = await _activities(models)._price_usage([_record(0, 0)])
    assert (usage.cost_usd, usage.cost_source) == (None, "unpriced")


async def test_a_generation_with_a_billed_figure_and_no_tokens_is_billed() -> None:
    usage = await _activities(_Models())._price_usage(
        [
            _record(
                0, 0, provider="openrouter", model="minimax/hailuo-3-max", cost_usd=Decimal("0.48")
            )
        ]
    )
    assert (usage.cost_usd, usage.cost_source) == (Decimal("0.48"), "billed")


async def test_a_local_provider_with_no_tokens_is_still_free() -> None:
    usage = await _activities(_Models())._price_usage([_record(0, 0, provider="fake", model="m")])
    assert (usage.cost_usd, usage.cost_source) == (Decimal(0), "free")


async def test_no_records_at_all_leaves_the_step_unsourced() -> None:
    usage = await _activities(_Models())._price_usage([])
    assert (usage.cost_usd, usage.cost_source) == (None, None)
    assert (usage.tokens_in, usage.tokens_out) == (0, 0)


async def test_the_price_book_is_read_once_per_model_not_once_per_turn() -> None:
    """An agent loop reports one record per turn and they are all the same
    model; a lookup per record would be a round trip per turn."""
    models = _Models({("anthropic", "claude-sonnet-4-5"): SONNET})
    await _activities(models)._price_usage([_record(100, 10) for _ in range(6)])
    assert models.lookups == [("anthropic", "claude-sonnet-4-5")]


async def test_without_a_models_seam_the_ladder_still_prices_what_it_can() -> None:
    """No price book is not the same as no price. The catalog rung still
    answers, where this used to hand back a flat zero."""
    usage = await _activities(None)._price_usage([_record(1000, 1000)])
    assert usage.cost_source == "catalog"
    assert usage.cost_usd == Decimal("0.0180000000")


@pytest.mark.parametrize("billed", [0.005, "0.005", None])
async def test_only_a_decimal_billed_figure_is_trusted(billed: Any) -> None:
    """`report_usage` types this as `Decimal | None`. A float that slipped
    through another producer would carry binary noise into the ledger, so it
    falls through to the ladder instead."""
    models = _Models({("anthropic", "claude-sonnet-4-5"): SONNET})
    usage = await _activities(models)._price_usage([_record(1000, 0, cost_usd=billed)])
    assert usage.cost_source == "listed"
    assert usage.cost_usd == Decimal("0.0030000000")
