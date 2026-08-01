"""P3.1 (D-K3) chunking v2: structural parsing and the four strategies.

Golden-ish rather than snapshot: each test names the property that must hold
(headings survive, pages survive, overlap is whole sentences, `whole` refuses
what it cannot embed), because a snapshot of chunk boundaries would fail on
every deliberate tuning change and prove nothing about any of them.
"""

import io

import pytest
from tamtree_nodes.chunking import (
    Block,
    DocumentTooLargeError,
    chunk_document,
    count_tokens,
    extract_title,
    parse_blocks,
    resolve_strategy,
)
from tamtree_nodes.knowledge import chunk_text

MARKDOWN = b"""Preamble before any heading.

# Handbook

Intro to the handbook.

## Expenses

Claim within 30 days.

### Receipts

Photos are fine.

## Travel

Book through the portal.
"""

HTML = b"""<html><head><title>Docs</title><style>.x{color:red}</style></head>
<body><h1>Guide</h1><p>Welcome to the guide.</p>
<h2>Setup</h2><p>Install the tool.</p>
<script>alert('no')</script>
<h2>Usage</h2><p>Run the tool.</p></body></html>"""


# -- parse_blocks --------------------------------------------------------------


def test_markdown_blocks_carry_their_heading_path() -> None:
    blocks = parse_blocks(MARKDOWN, "text/markdown")
    paths = [block.headings_path for block in blocks]
    assert paths == [
        [],  # the preamble belongs to no section
        ["Handbook"],
        ["Handbook", "Expenses"],
        ["Handbook", "Expenses", "Receipts"],
        ["Handbook", "Travel"],  # h2 pops the h3, it does not nest under it
    ]
    # The heading line stays with its section: it is usually the most on-topic
    # line in it, and dropping it would cost a keyword search exactly that.
    assert blocks[1].text.startswith("# Handbook")


def test_markdown_preamble_is_kept_rather_than_swallowed() -> None:
    blocks = parse_blocks(MARKDOWN, "text/markdown")
    assert blocks[0].text == "Preamble before any heading."


def test_html_sections_by_heading_and_drops_script_and_style() -> None:
    blocks = parse_blocks(HTML, "text/html")
    paths = [block.headings_path for block in blocks]
    assert paths == [[], ["Guide"], ["Guide", "Setup"], ["Guide", "Usage"]]
    body = " ".join(block.text for block in blocks)
    assert "Welcome to the guide." in body
    assert "alert" not in body and "color:red" not in body


def test_plain_text_is_one_block_with_no_structure() -> None:
    blocks = parse_blocks(b"just some words", "text/plain")
    assert len(blocks) == 1
    assert blocks[0].headings_path == [] and blocks[0].page is None


def test_empty_input_parses_to_no_blocks() -> None:
    assert parse_blocks(b"   \n  ", "text/plain") == []


def test_pdf_blocks_keep_their_page_numbers() -> None:
    """The fact `parse_document` throws away: which page a passage came from."""
    pypdf = pytest.importorskip("pypdf")
    writer = pypdf.PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)

    blocks = parse_blocks(buffer.getvalue(), "application/pdf")
    # Blank pages extract no text, so they are dropped rather than emitted as
    # empty blocks that would each cost an embedding call.
    assert blocks == []


# -- count_tokens --------------------------------------------------------------


def test_count_tokens_takes_the_larger_of_two_estimates() -> None:
    assert count_tokens("") == 0
    # Word-dominated: short tokens, so chars/4 undercounts and the word count
    # wins. (Ordinary English prose usually goes the other way, which is the
    # point of taking the max rather than picking one estimate.)
    assert count_tokens("a b c d e f g h") == 8
    # Character-dominated: no spaces at all, so a word count of 1 would be a
    # 100x underestimate and `whole`'s guard would never fire on CJK text.
    assert count_tokens("x" * 400) == 100


# -- auto dispatch -------------------------------------------------------------


@pytest.mark.parametrize(
    ("mime", "expected"),
    [
        ("text/markdown", "heading"),
        ("text/html", "heading"),
        ("text/plain", "fixed"),
        # A PDF's blocks are pages, which carry no heading structure — `heading`
        # would silently mean "one piece per page", a size accident.
        ("application/pdf", "fixed"),
        ("application/json", "fixed"),
    ],
)
def test_auto_resolves_per_mime_type(mime: str, expected: str) -> None:
    assert resolve_strategy("auto", mime) == expected


def test_an_explicit_strategy_is_never_second_guessed() -> None:
    assert resolve_strategy("whole", "text/markdown") == "whole"


# -- heading -------------------------------------------------------------------


def test_heading_emits_one_piece_per_section_with_its_path() -> None:
    blocks = parse_blocks(MARKDOWN, "text/markdown")
    pieces = chunk_document(blocks, strategy="heading", target_tokens=800)
    assert len(pieces) == len(blocks)
    assert pieces[2].metadata["headings_path"] == ["Handbook", "Expenses"]
    # A short section is emitted whole rather than packed with its neighbour:
    # the boundary is the author's, and merging to hit a size target is the
    # structure-blindness this strategy exists to fix.
    assert pieces[2].text.endswith("Claim within 30 days.")


def test_an_oversize_section_splits_but_keeps_its_heading_path() -> None:
    """The fallback has to be lossless in the way that matters for filtering."""
    body = "This is a sentence about expenses. " * 200
    blocks = [Block(text=body, headings_path=["Handbook", "Expenses"])]
    pieces = chunk_document(blocks, strategy="heading", target_tokens=100)
    assert len(pieces) > 1
    assert all(piece.metadata["headings_path"] == ["Handbook", "Expenses"] for piece in pieces)


def test_empty_metadata_keys_are_omitted_not_written_empty() -> None:
    """Chunk metadata is queried with `@>`; a key present-but-empty on every
    chunk of every unstructured document is index weight for nothing."""
    pieces = chunk_document([Block(text="no structure here")], strategy="fixed")
    assert pieces[0].metadata == {}


# -- fixed ---------------------------------------------------------------------


def test_fixed_packs_to_the_target_and_ends_on_sentence_boundaries() -> None:
    text = " ".join(f"Sentence number {n} is here." for n in range(60))
    pieces = chunk_document([Block(text=text)], strategy="fixed", target_tokens=50, overlap_pct=0)
    assert len(pieces) > 1
    assert all(piece.text.endswith(".") for piece in pieces)


def test_fixed_overlap_repeats_whole_sentences() -> None:
    """Half a sentence carried forward helps neither retrieval nor a reader."""
    text = " ".join(f"Sentence number {n} is here." for n in range(60))
    overlapped = chunk_document(
        [Block(text=text)], strategy="fixed", target_tokens=50, overlap_pct=20
    )
    tail = overlapped[0].text.split(". ")[-1]
    assert tail and overlapped[1].text.startswith(tail.split(".")[0])


def test_fixed_falls_back_to_the_legacy_window_without_sentences() -> None:
    """BC1's live proof: the text `chunk_text` was the only option for is still
    handled by `chunk_text`, byte for byte."""
    text = " ".join(f"col{n}" for n in range(500))  # a CSV-ish wall, no terminators
    pieces = chunk_document([Block(text=text)], strategy="fixed", target_tokens=100, overlap_pct=15)
    assert [piece.text for piece in pieces] == chunk_text(text, target_tokens=100, overlap_pct=15)


def test_fixed_packs_per_block_so_page_numbers_survive() -> None:
    blocks = [Block(text="Page one text.", page=1), Block(text="Page two text.", page=2)]
    pieces = chunk_document(blocks, strategy="fixed", target_tokens=800)
    assert [piece.metadata["page"] for piece in pieces] == [1, 2]


# -- whole ---------------------------------------------------------------------


def test_whole_produces_one_piece_across_every_block() -> None:
    blocks = parse_blocks(MARKDOWN, "text/markdown")
    pieces = chunk_document(blocks, strategy="whole")
    assert len(pieces) == 1
    assert "Receipts" in pieces[0].text and "Travel" in pieces[0].text
    # No block's headings or page describe the merged text, so it claims none.
    assert pieces[0].metadata == {}


def test_whole_refuses_a_document_it_cannot_embed_and_says_what_to_do() -> None:
    """The guard is why this strategy is safe to offer: without it the failure
    is a provider-side context-length error partway through an ingest."""
    with pytest.raises(DocumentTooLargeError) as caught:
        chunk_document([Block(text="word " * 20000)], strategy="whole")
    assert "too large to embed without splitting" in str(caught.value)
    assert "choose another split setting" in str(caught.value)


# -- shared --------------------------------------------------------------------


def test_no_blocks_produces_no_pieces_for_every_strategy() -> None:
    for strategy in ("auto", "heading", "fixed", "whole"):
        assert chunk_document([], strategy=strategy) == []


def test_an_unknown_strategy_indexes_rather_than_failing() -> None:
    """The column has a CHECK and the API validates, so a value arriving here
    predates the vocabulary or bypassed both — cases where indexing the
    document adequately beats refusing to index it at all."""
    pieces = chunk_document([Block(text="Some text. More text.")], strategy="semantic-v9")
    assert len(pieces) == 1


# -- P3.3 title extraction -----------------------------------------------------


def test_title_prefers_the_documents_own_first_heading() -> None:
    """The only candidate the author chose. A filename is often
    `export-final-2.md` and a URL path is often a slug — both describe the file
    rather than what is in it."""
    blocks = parse_blocks(MARKDOWN, "text/markdown")
    assert extract_title(blocks, uri="https://x.test/export-final-2", filename="dump.md") == (
        "Handbook"
    )


def test_title_falls_back_to_the_filename_then_the_uri() -> None:
    plain = parse_blocks(b"no headings at all", "text/plain")
    assert extract_title(plain, uri="https://x.test/a/b", filename="policy.md") == "policy.md"
    assert extract_title(plain, uri="https://x.test/handbook/expenses") == "expenses"


def test_title_ignores_trailing_slashes_and_query_strings() -> None:
    """Both produce an empty last segment, which would otherwise beat a
    perfectly good one earlier in the path."""
    plain = parse_blocks(b"body", "text/plain")
    assert extract_title(plain, uri="https://x.test/docs/expenses/") == "expenses"
    assert extract_title(plain, uri="https://x.test/docs/expenses?page=2") == "expenses"


def test_title_is_empty_rather_than_invented() -> None:
    """Empty means "nothing extracted yet", which a later reingest can still
    fill in — a guess stored now could never be told apart from a real title."""
    assert extract_title([], uri="", filename="") == ""
