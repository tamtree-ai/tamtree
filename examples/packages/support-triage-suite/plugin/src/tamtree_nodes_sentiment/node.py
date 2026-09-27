"""A pure-Python heuristic sentiment node — the Path B custom node (§20.5).

No network, no models, no dependencies: it classifies each item's text with a
tiny lexicon so it runs identically everywhere, including CI with no credentials.
A real node would call a model or a service; this one is deliberately trivial so
the example package stays hermetic and its eval scores are deterministic.
"""

from typing import ClassVar

from tamtree_plugin_sdk import ExecutionContext, Item

from tamtree_nodes_sentiment.manifest import MANIFEST

_POSITIVE = frozenset(
    {"great", "love", "thanks", "thank", "excellent", "happy", "perfect", "awesome", "good"}
)
_NEGATIVE = frozenset(
    {"broken", "terrible", "hate", "angry", "refund", "cancel", "awful", "worst", "bad", "urgent"}
)


def score_text(text: str) -> tuple[str, float]:
    """Classify `text` into (label, score) where score is in [-1, 1]. Pure and
    dependency-free so it is trivially unit-testable with a plain assertion."""
    words = [w.strip(".,!?;:'\"").lower() for w in text.split()]
    hits = sum(w in _POSITIVE for w in words) - sum(w in _NEGATIVE for w in words)
    total = sum(w in _POSITIVE or w in _NEGATIVE for w in words) or 1
    score = max(-1.0, min(1.0, hits / total))
    if score > 0.15:
        return "positive", score
    if score < -0.15:
        return "negative", score
    return "neutral", score


class SentimentNode:
    """Adds `sentiment` (label) and `sentiment_score` (float) to every item."""

    name: ClassVar[str] = MANIFEST.name
    manifest = MANIFEST

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        field = str(ctx.param("text_field") or "text")
        out: list[Item] = []
        for item in ctx.input_items():
            text = str(item.json_.get(field, ""))
            label, score = score_text(text)
            payload = {**item.json_, "sentiment": label, "sentiment_score": round(score, 4)}
            out.append(Item.model_validate({"json": payload, "binary": item.binary}))
        return {"main": out}
