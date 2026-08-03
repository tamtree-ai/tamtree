"""§17.5 knowledge-base config vocabularies — the words a KB's settings may use.

These are contract, not implementation: the API validates against them, the
migrations' CHECKs mirror them, and `tamtree_nodes` implements them. They live
here for the same reason `DISTANCE_METRICS` lives in `vectorstore.py` — the
server has to name them to build its DTOs, and the server may not import a
plugin package at module import time (§20.1: `make kernel-smoke` boots the API
with zero plugins installed, and a module-level `from tamtree_nodes import ...`
anywhere on the `create_app` path fails that boot outright).

So: one definition here, imported by both sides. `tamtree_nodes` re-exports
them under its own names, which is why adding a strategy or a prep mode is
still one edit rather than three.
"""

__all__ = [
    "CHUNK_STRATEGIES",
    "DEFAULT_CRAWL_PAGES",
    "MAX_CRAWL_PAGES",
    "PREP_MODES",
]

#: The per-KB `chunk_strategy` vocabulary, mirrored by migration 0074's CHECK.
CHUNK_STRATEGIES: tuple[str, ...] = ("auto", "heading", "fixed", "whole")

#: What a document's text may be put through before chunking (P7.3). `none` is
#: the default and the pre-P7.3 behaviour exactly. No CHECK backs this one —
#: see migration 0079 — so an unknown value falls back to `none`.
PREP_MODES: tuple[str, ...] = ("none", "summarize", "code")

#: P6.2 (D-K7) crawl bounds. The default is small on purpose — a first crawl
#: should finish while the user is still watching it — and the cap is what stops
#: a typo'd seed from enumerating a whole CDN. Both are per crawl document, and
#: a site needing more is better modelled as several seeded crawls.
DEFAULT_CRAWL_PAGES = 25
MAX_CRAWL_PAGES = 100
