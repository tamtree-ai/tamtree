"""T5: the one cost-resolution ladder — billed > listed > free > catalog > unpriced.

These exist because the bug this subproject fixes was *invisible*: an unpriced
model produced `Decimal(0)`, indistinguishable in a sum from a genuinely free
one, and 464,710 real OpenRouter tokens sat in the ledger at $0.000000 for two
months without a single test noticing.
"""

from decimal import Decimal

import pytest
from tamtree_kernel.pricing import resolve_cost, weakest_source

SONNET = {"input_per_1k": Decimal("0.003"), "output_per_1k": Decimal("0.015")}


def test_billed_wins_and_is_not_recomputed() -> None:
    """A billed figure carries caching and routing discounts list rates do not.
    It is returned as given — arithmetic on it would erase exactly that."""
    cost, source = resolve_cost(
        tokens_in=1_000_000,
        tokens_out=1_000_000,
        provider="openrouter",
        model="anthropic/claude-sonnet-4.5",
        billed_usd=Decimal("0.0123456789"),
        listed=SONNET,
    )
    assert source == "billed"
    assert cost == Decimal("0.0123456789")


def test_listed_beats_catalog_because_it_is_the_operator_s_negotiated_rate() -> None:
    cost, source = resolve_cost(
        tokens_in=2000,
        tokens_out=1000,
        provider="anthropic",
        model="claude-sonnet-4-5",
        listed={"input_per_1k": Decimal("0.001"), "output_per_1k": Decimal("0.002")},
    )
    assert source == "listed"
    assert cost == Decimal("0.0040000000")  # 2 * .001 + 1 * .002, not the catalog's .021


def test_catalog_prices_a_model_with_no_price_book_row() -> None:
    cost, source = resolve_cost(
        tokens_in=2000, tokens_out=1000, provider="anthropic", model="claude-sonnet-4-5"
    )
    assert source == "catalog"
    assert cost == Decimal("0.0210000000")


def test_catalog_reaches_an_openrouter_model_through_its_vendor_prefix() -> None:
    """OpenRouter models arrive already namespaced, so the vendor's own catalog
    key is the tail after the first slash — the third key shape."""
    cost, source = resolve_cost(
        tokens_in=1000,
        tokens_out=0,
        provider="openrouter",
        model="anthropic/claude-sonnet-4-5",
    )
    assert source == "catalog"
    assert cost is not None and cost > 0


def test_local_providers_are_free_not_catalogued() -> None:
    """`fake` is unknown to litellm and `ollama` carries a zero row in it. Both
    are zero for the same reason, so both must carry the same label."""
    for provider in ("fake", "ollama"):
        cost, source = resolve_cost(
            tokens_in=5000, tokens_out=5000, provider=provider, model="llama3"
        )
        assert (cost, source) == (Decimal(0), "free")


def test_a_local_base_url_is_free_whatever_the_provider_is_called() -> None:
    cost, source = resolve_cost(
        tokens_in=1000, tokens_out=1000, provider="openai", model="gpt-4o-mini", is_local=True
    )
    assert (cost, source) == (Decimal(0), "free")


def test_a_listed_rate_still_wins_over_free() -> None:
    """An operator who prices self-hosted capacity has said what it costs."""
    cost, source = resolve_cost(
        tokens_in=1000, tokens_out=0, provider="ollama", model="llama3", listed=SONNET
    )
    assert (cost, source) == (Decimal("0.0030000000"), "listed")


def test_an_unknown_model_is_unpriced_and_never_zero() -> None:
    """The bug, in one assertion: `None` can be counted and reported on; a zero
    disappears into a sum and reads as free."""
    cost, source = resolve_cost(tokens_in=464_710, tokens_out=1000, provider="acme", model="acme-1")
    assert cost is None
    assert source == "unpriced"


def test_zero_tokens_are_never_priced_at_a_per_token_rate() -> None:
    """A generation call reports no tokens. Every rung below `billed` is a
    per-token rate, and rate x 0 is a `$0` that reads as free — whether the rate
    came from the price book or the catalog."""
    assert resolve_cost(
        tokens_in=0, tokens_out=0, provider="anthropic", model="claude-sonnet-4-5", listed=SONNET
    ) == (None, "unpriced")
    assert resolve_cost(tokens_in=0, tokens_out=0, provider="openai", model="gpt-4o-mini") == (
        None,
        "unpriced",
    )


def test_zero_tokens_with_a_billed_figure_or_a_local_provider_still_price() -> None:
    assert resolve_cost(
        tokens_in=0, tokens_out=0, provider="openrouter", model="x", billed_usd=Decimal("0.48")
    ) == (Decimal("0.4800000000"), "billed")
    assert resolve_cost(tokens_in=0, tokens_out=0, provider="fake", model="m") == (
        Decimal(0),
        "free",
    )


def test_sub_micro_dollar_calls_survive_the_scale() -> None:
    """numeric(12,6) rounded a cheap embedding to nothing; T8 widens it to
    numeric(18,10) and the ladder already quantizes there."""
    cost, _ = resolve_cost(
        tokens_in=1,
        tokens_out=0,
        provider="openai",
        model="gpt-4o-mini",
        listed={"input_per_1k": Decimal("0.00015"), "output_per_1k": Decimal("0.0006")},
    )
    assert cost == Decimal("0.0000001500")


def test_negative_tokens_are_rejected() -> None:
    with pytest.raises(ValueError):
        resolve_cost(tokens_in=-1, tokens_out=0, provider="anthropic", model="claude-sonnet-4-5")


def test_weakest_source_reports_the_least_trustworthy_rung() -> None:
    """A step that priced four calls exactly and one not at all is not exact."""
    assert weakest_source(["billed", "billed", "unpriced"]) == "unpriced"
    assert weakest_source(["billed", "catalog"]) == "catalog"
    # `free` is an exact zero, so it does not drag a step down.
    assert weakest_source(["listed", "free"]) == "listed"
    assert weakest_source(["free", "catalog"]) == "catalog"
    assert weakest_source(["billed", "listed"]) == "listed"
    assert weakest_source([]) == "unpriced"
