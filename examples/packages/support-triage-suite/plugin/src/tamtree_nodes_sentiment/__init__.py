"""tamtree-nodes-sentiment — a worked-example custom node (§20.5, Path B).

The `tamtree.nodes` entry point returns `NODES`, the list of node classes this
plugin registers; the microkernel discovers it exactly like the built-in nodes.
"""

from tamtree_nodes_sentiment.node import SentimentNode, score_text

NODES = [SentimentNode]

__all__ = ["NODES", "SentimentNode", "score_text"]
