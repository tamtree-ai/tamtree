import pytest
from tamtree_plugin_sdk import Chunk, ScoredChunk, rrf_fuse


def chunk(chunk_id: str) -> Chunk:
    return Chunk(id=chunk_id, document_id="d1", ord=0, text=chunk_id, embedding=None)


def scored(chunk_id: str, score: float) -> ScoredChunk:
    return ScoredChunk(chunk=chunk(chunk_id), score=score)


def test_rrf_fusion_math_k60() -> None:
    dense = [scored("c1", 0.9), scored("c2", 0.8), scored("c3", 0.7)]
    keyword = [scored("c2", 5.0), scored("c3", 3.0)]

    fused = rrf_fuse([dense, keyword])
    by_id = {s.chunk.id: s.score for s in fused}

    assert by_id["c1"] == pytest.approx(1 / 61)
    assert by_id["c2"] == pytest.approx(1 / 62 + 1 / 61)
    assert by_id["c3"] == pytest.approx(1 / 63 + 1 / 62)
    assert [s.chunk.id for s in fused] == ["c2", "c3", "c1"]


def test_rrf_rank_beats_raw_score() -> None:
    dense = [scored("a", 0.51), scored("b", 0.50)]
    keyword = [scored("a", 1.0)]
    fused = rrf_fuse([dense, keyword])
    assert fused[0].chunk.id == "a"
    assert fused[0].score == pytest.approx(1 / 61 + 1 / 61)


def test_rrf_ties_break_on_chunk_id() -> None:
    fused = rrf_fuse([[scored("z", 1.0)], [scored("a", 1.0)]])
    assert [s.chunk.id for s in fused] == ["a", "z"]
    assert fused[0].score == fused[1].score == pytest.approx(1 / 61)


def test_rrf_top_k_truncates() -> None:
    dense = [scored("c1", 0.9), scored("c2", 0.8), scored("c3", 0.7)]
    fused = rrf_fuse([dense], top_k=2)
    assert [s.chunk.id for s in fused] == ["c1", "c2"]


def test_rrf_custom_k() -> None:
    fused = rrf_fuse([[scored("c1", 0.9)]], k=1)
    assert fused[0].score == pytest.approx(1 / 2)


# -- D-K1 weighted fusion ------------------------------------------------------
#
# The fixture is built so the two lists disagree: `d_only` is dense-exclusive,
# `k_only` keyword-exclusive, and `both` sits mid-table in each. Sweeping alpha
# should therefore walk the winner from the keyword end to the dense end, which
# is exactly the behaviour the "Keywords <-> Meaning" slider promises.
_DENSE = [scored("d_only", 0.9), scored("both", 0.8)]
_KEYWORD = [scored("k_only", 5.0), scored("both", 3.0)]


def _order(alpha: float | None) -> list[str]:
    weights = None if alpha is None else [alpha, 1.0 - alpha]
    return [s.chunk.id for s in rrf_fuse([_DENSE, _KEYWORD], weights=weights)]


def test_uniform_weights_are_ranking_identical_to_unweighted() -> None:
    """BC1's load-bearing equality: alpha=0.5 must not reorder anything.

    A uniform weight scales every fused score by the same factor, so the order
    is preserved exactly — which is why an existing KB can be given a NULL alpha
    (bound as 0.5/0.5) without its retrieval changing at all.
    """
    assert _order(0.5) == _order(None)
    halved = rrf_fuse([_DENSE, _KEYWORD], weights=[0.5, 0.5])
    unweighted = rrf_fuse([_DENSE, _KEYWORD])
    for weighted_chunk, plain in zip(halved, unweighted, strict=True):
        assert weighted_chunk.chunk.id == plain.chunk.id
        assert weighted_chunk.score == pytest.approx(plain.score * 0.5)


@pytest.mark.parametrize(
    ("alpha", "preferred"),
    [(0.0, "k_only"), (0.25, "k_only"), (0.75, "d_only"), (1.0, "d_only")],
)
def test_alpha_sweeps_which_exclusive_list_is_preferred(alpha: float, preferred: str) -> None:
    """Sweeping alpha reorders the two lists' exclusive hits relative to each
    other — the whole promise of the "Keywords <-> Meaning" control."""
    order = _order(alpha)
    other = "d_only" if preferred == "k_only" else "k_only"
    assert order.index(preferred) < order.index(other)


def test_weighting_does_not_penalize_a_chunk_both_lists_agree_on() -> None:
    """`both` tops the ranking at every non-extreme alpha, and that is correct
    rather than a bug in the weighting.

    Weights sum to 1, so a chunk found by *both* retrievers keeps its full
    combined score whatever the balance, while an exclusive chunk is scaled
    down by its list's share. Cross-list agreement is the strongest evidence
    RRF has, and tuning the balance is not meant to discard it — that is why
    alpha tunes a preference and does not act as a filter.
    """
    for alpha in (0.25, 0.5, 0.75):
        assert _order(alpha)[0] == "both"


def test_alpha_extremes_zero_out_the_other_list() -> None:
    """alpha=1 must not merely *outrank* the keyword list — it must contribute
    nothing, so a keyword-exclusive chunk scores 0 rather than a small amount."""
    dense_only = {s.chunk.id: s.score for s in rrf_fuse([_DENSE, _KEYWORD], weights=[1.0, 0.0])}
    assert dense_only["k_only"] == pytest.approx(0.0)
    assert dense_only["d_only"] == pytest.approx(1 / 61)

    keyword_only = {s.chunk.id: s.score for s in rrf_fuse([_DENSE, _KEYWORD], weights=[0.0, 1.0])}
    assert keyword_only["d_only"] == pytest.approx(0.0)
    assert keyword_only["k_only"] == pytest.approx(1 / 61)


def test_weights_are_applied_per_list_not_per_chunk() -> None:
    fused = {s.chunk.id: s.score for s in rrf_fuse([_DENSE, _KEYWORD], weights=[0.75, 0.25])}
    assert fused["both"] == pytest.approx(0.75 * (1 / 62) + 0.25 * (1 / 62))
    assert fused["d_only"] == pytest.approx(0.75 * (1 / 61))
    assert fused["k_only"] == pytest.approx(0.25 * (1 / 61))


def test_weights_length_must_match_rankings() -> None:
    with pytest.raises(ValueError, match="2 entries for 1 rankings"):
        rrf_fuse([_DENSE], weights=[0.5, 0.5])
