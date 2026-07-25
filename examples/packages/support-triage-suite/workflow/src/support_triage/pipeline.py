"""The intake pipeline: classify an incoming ticket's sentiment.

A ticket arrives on the manual trigger; the custom `support.sentiment` node
(from the sibling `plugin/`, exposed to the authoring SDK as `nodes.sentiment`)
tags each item with `sentiment` + `sentiment_score`. A real deployment would fan
the negative ones to the triage crew; kept to two nodes here so the compiled
artifact stays the focus of the walkthrough.
"""

from tamtree_authoring import Pipeline, node, nodes


def build() -> Pipeline:
    pipeline = Pipeline("intake")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> classify
    return pipeline
