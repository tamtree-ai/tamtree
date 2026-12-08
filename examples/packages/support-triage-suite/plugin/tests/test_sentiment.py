"""The node's own tests — pure logic, no engine, no network."""

from tamtree_nodes_sentiment import score_text


def test_positive_text() -> None:
    label, score = score_text("Thanks, this is great and I love it!")
    assert label == "positive"
    assert score > 0


def test_negative_text() -> None:
    label, score = score_text("This is broken and terrible, I want a refund")
    assert label == "negative"
    assert score < 0


def test_neutral_text() -> None:
    label, _ = score_text("My order number is 12345")
    assert label == "neutral"


def test_manifest_is_valid() -> None:
    from tamtree_nodes_sentiment.manifest import MANIFEST

    assert MANIFEST.name == "support.sentiment"
    assert MANIFEST.version == 1
    assert [p.name for p in MANIFEST.params] == ["text_field"]
