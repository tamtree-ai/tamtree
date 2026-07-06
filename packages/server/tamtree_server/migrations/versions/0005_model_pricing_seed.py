"""P4.1 model layer (§WS3): seed the global `model_pricing` price book with
common providers. Rows are a starting point and stay editable through the
models API; re-running is a no-op (`ON CONFLICT DO NOTHING`), and rows the
operator has edited are never reset.

Prices are USD per 1k tokens (the §10.2 column unit), taken from the
providers' published per-1M rates at seed time. Local (`ollama`) and the dev
FakeModel cost nothing.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

# (provider, model, input_per_1k, output_per_1k) — USD per 1k tokens.
SEED_PRICES = (
    ("anthropic", "claude-fable-5", "0.010000", "0.050000"),
    ("anthropic", "claude-opus-4-8", "0.005000", "0.025000"),
    ("anthropic", "claude-sonnet-5", "0.003000", "0.015000"),
    ("anthropic", "claude-haiku-4-5", "0.001000", "0.005000"),
    ("openai", "gpt-4o", "0.002500", "0.010000"),
    ("openai", "gpt-4o-mini", "0.000150", "0.000600"),
    ("ollama", "llama3.2", "0.000000", "0.000000"),
    ("fake", "fakemodel", "0.000000", "0.000000"),
)


def upgrade() -> None:
    values = ", ".join(
        f"('{provider}', '{model}', {input_per_1k}, {output_per_1k})"
        for provider, model, input_per_1k, output_per_1k in SEED_PRICES
    )
    op.execute(
        "INSERT INTO model_pricing (provider, model, input_per_1k, output_per_1k) "
        f"VALUES {values} ON CONFLICT (provider, model) DO NOTHING"
    )


def downgrade() -> None:
    pairs = ", ".join(f"('{provider}', '{model}')" for provider, model, _, _ in SEED_PRICES)
    op.execute(f"DELETE FROM model_pricing WHERE (provider, model) IN ({pairs})")
