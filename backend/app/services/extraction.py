"""Text extraction and preprocessing for uploaded documents."""

import io
import re
import unicodedata

from pypdf import PdfReader
from pypdf.errors import PdfReadError

SUPPORTED_TYPES = {".pdf": "pdf", ".txt": "txt", ".md": "markdown", ".markdown": "markdown"}


class ExtractionError(ValueError):
    """Raised when a file cannot be turned into usable text."""


def detect_file_type(filename: str) -> str:
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in SUPPORTED_TYPES:
        allowed = ", ".join(sorted(SUPPORTED_TYPES))
        raise ExtractionError(f"Unsupported file type '{suffix or filename}'. Allowed: {allowed}")
    return SUPPORTED_TYPES[suffix]


def extract_text(data: bytes, file_type: str) -> str:
    if file_type == "pdf":
        raw = _extract_pdf(data)
    else:
        raw = _decode_text(data)
        if file_type == "markdown":
            raw = strip_markdown(raw)
    text = clean_text(raw)
    if not text:
        raise ExtractionError("No extractable text found in the document.")
    return text


def _extract_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except (PdfReadError, ValueError, KeyError) as exc:
        raise ExtractionError(f"Could not read PDF: {exc}") from exc
    # Blank line between pages keeps page boundaries visible to the chunkers.
    return "\n\n".join(pages)


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def strip_markdown(text: str) -> str:
    """Remove Markdown syntax that adds noise to embeddings, keeping the readable text."""
    text = re.sub(r"```.*?\n(.*?)```", r"\1", text, flags=re.DOTALL)  # keep code body, drop fences
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # images -> alt text
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links -> link text
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"^\s{0,3}>\s?", "", text, flags=re.MULTILINE)  # blockquotes
    text = re.sub(r"^\s*([-*+]|\d+\.)\s+", "", text, flags=re.MULTILINE)  # list markers
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)  # bold
    text = re.sub(r"(?<!\w)([*_])(.+?)\1(?!\w)", r"\2", text)  # italics
    text = re.sub(r"`([^`]+)`", r"\1", text)  # inline code
    text = re.sub(r"^\s*([-*_]\s*){3,}$", "", text, flags=re.MULTILINE)  # horizontal rules
    return text


def clean_text(text: str) -> str:
    """Normalize unicode and whitespace while preserving paragraph breaks."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # re-join words hyphenated across lines
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
