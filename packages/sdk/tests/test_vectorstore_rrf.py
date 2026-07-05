import pytest
from tamtree_sdk import Chunk, ScoredChunk, rrf_fuse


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
