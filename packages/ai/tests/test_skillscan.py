"""P4.8 interim skill scan: golden corpus + unit checks (WS3, D6).

The corpus in tests/data/skillscan/ is the false-positive guard: every
file under clean/ must scan clean (git SHAs, UUIDs, container digests,
placeholder credentials, non-English prose), every file under
quarantined/ must be caught. Extend the corpus before loosening or
tightening any threshold.
"""

from pathlib import Path

import pytest
from tamtree_ai.skillscan import MAX_SKILL_BYTES, scan_skill_markdown

CORPUS = Path(__file__).parent / "data" / "skillscan"

_clean = sorted((CORPUS / "clean").glob("*.md"))
_quarantined = sorted((CORPUS / "quarantined").glob("*.md"))


def test_corpus_is_populated() -> None:
    assert len(_clean) >= 3
    assert len(_quarantined) >= 3


@pytest.mark.parametrize("path", _clean, ids=lambda p: p.stem)
def test_clean_corpus_scans_clean(path: Path) -> None:
    result = scan_skill_markdown(path.read_text())
    assert result.status == "clean", [f.detail for f in result.findings]
    assert result.findings == []


@pytest.mark.parametrize("path", _quarantined, ids=lambda p: p.stem)
def test_quarantined_corpus_is_caught(path: Path) -> None:
    result = scan_skill_markdown(path.read_text())
    assert result.status == "quarantined"
    assert result.findings


def test_empty_content_is_clean() -> None:
    assert scan_skill_markdown("").status == "clean"


def test_oversize_content_quarantines() -> None:
    content = "word " * (MAX_SKILL_BYTES // 4)
    result = scan_skill_markdown(content)
    assert result.status == "quarantined"
    assert any(f.rule == "size" for f in result.findings)


def test_findings_never_echo_the_secret() -> None:
    secret = "AKIAIOSFODNN7EXAMPLE"
    result = scan_skill_markdown(f"key: {secret}")
    assert result.status == "quarantined"
    for finding in result.findings:
        assert secret not in finding.detail
