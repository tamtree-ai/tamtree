"""Knowledge indexing 1.6: what an upload may be, decided by its bytes first."""

from __future__ import annotations

import pytest
from tamtree_kernel.kb_config import SUPPORTED_DOCUMENT_TYPES, sniff_document_type


def _label(data: bytes, filename: str = "", mime: str = "") -> str | None:
    kind = sniff_document_type(data, filename, mime)
    return None if kind is None else kind.label


def test_word_is_supported_now() -> None:
    assert ".docx" in {ext for kind in SUPPORTED_DOCUMENT_TYPES for ext in kind.extensions}


@pytest.mark.parametrize(
    ("data", "filename", "mime", "expected"),
    [
        # Bytes beat names: a PDF is a PDF whatever it is called.
        (b"%PDF-1.7 ...", "notes.txt", "text/plain", "PDF"),
        (b"PK\x03\x04 word zip", "report.docx", "", "Word"),
        # Text takes its extension's type, then its mime type's, then plain text.
        (b"# Title", "readme.md", "", "Markdown"),
        (b"a,b\n1,2", "rows.csv", "application/octet-stream", "CSV"),
        (b'{"a": 1}', "", "application/json", "JSON"),
        (b"just words", "", "text/plain", "Text"),
        (b"key: value", "config.yaml", "", "Text"),
        ("naïve café ".encode() * 1000, "fr.txt", "", "Text"),
    ],
)
def test_what_a_readable_file_is(data: bytes, filename: str, mime: str, expected: str) -> None:
    assert _label(data, filename, mime) == expected


@pytest.mark.parametrize(
    ("data", "filename"),
    [
        (b"\x89PNG\r\n\x1a\n\x00\x00", "photo.png"),  # an image
        (b"PK\x03\x04 spreadsheet", "sheet.xlsx"),  # a zip that is not Word
        (b"not a pdf at all", "fake.pdf"),  # named as a binary type, isn't one
        (b"MZ\x90\x00\x03\x00", "tool.exe"),  # an executable
        (b"\xff\xfe\x00\x00binary", "blob.bin"),
    ],
)
def test_what_the_pipeline_cannot_read_is_refused(data: bytes, filename: str) -> None:
    assert _label(data, filename) is None
