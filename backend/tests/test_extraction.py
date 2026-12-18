import pytest

from app.services.extraction import (
    ExtractionError,
    clean_text,
    detect_file_type,
    extract_text,
    strip_markdown,
)
from tests.helpers import make_pdf


def test_detect_file_type():
    assert detect_file_type("a.PDF") == "pdf"
    assert detect_file_type("notes.md") == "markdown"
    assert detect_file_type("x.txt") == "txt"
    with pytest.raises(ExtractionError):
        detect_file_type("image.png")
    with pytest.raises(ExtractionError):
        detect_file_type("no_extension")


def test_clean_text_normalizes_whitespace_and_hyphenation():
    raw = "Retrie-\nval   augmented\r\n\r\n\r\n\r\ngeneration\t is  useful"
    assert clean_text(raw) == "Retrieval augmented\n\ngeneration is useful"


def test_strip_markdown_keeps_readable_text():
    md = "# Title\n\nSome **bold** and *italic* text with a [link](http://x.com).\n\n- item one\n- item two"
    stripped = strip_markdown(md)
    assert "Title" in stripped and "#" not in stripped
    assert "bold" in stripped and "**" not in stripped
    assert "link" in stripped and "http" not in stripped
    assert "item one" in stripped and "- item" not in stripped


def test_extract_pdf():
    pdf = make_pdf(["Hello PDF world.", "Second line here."])
    text = extract_text(pdf, "pdf")
    assert "Hello PDF world." in text
    assert "Second line here." in text


def test_extract_invalid_pdf_raises():
    with pytest.raises(ExtractionError):
        extract_text(b"not a pdf at all", "pdf")


def test_extract_empty_text_raises():
    with pytest.raises(ExtractionError):
        extract_text(b"   \n\n  ", "txt")
