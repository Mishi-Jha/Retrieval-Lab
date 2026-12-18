"""Chunking strategies.

All sizes are measured in characters. Every chunk keeps its exact character offsets
into the source text, so retrieved chunks can always be traced back to the source.

Strategies:
  fixed      - sliding windows of `size` characters; ignores word/sentence boundaries.
  recursive  - splits on paragraphs, then lines, sentences and words until pieces fit,
               then merges neighbouring pieces up to `size`.
  sentence   - packs whole sentences into chunks up to `size`.
"""

import re
from dataclasses import dataclass

STRATEGIES = ("fixed", "recursive", "sentence")
RECURSIVE_SEPARATORS = ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+|\n{2,}")


@dataclass(frozen=True)
class Chunk:
    text: str
    start: int
    end: int


def validate_params(strategy: str, size: int, overlap: int) -> None:
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown chunking strategy '{strategy}'. Choose one of {STRATEGIES}.")
    if not 20 <= size <= 20000:
        raise ValueError("chunk_size must be between 20 and 20000 characters.")
    if not 0 <= overlap < size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size.")


def chunk_text(text: str, strategy: str, size: int, overlap: int = 0) -> list[Chunk]:
    validate_params(strategy, size, overlap)
    if not text.strip():
        return []
    if strategy == "fixed":
        spans = _fixed_spans(len(text), size, overlap)
    elif strategy == "recursive":
        spans = _merge(_recursive_pieces(text, 0, len(text), size, RECURSIVE_SEPARATORS), size, overlap)
    else:
        spans = _merge(_sentence_pieces(text), size, overlap)
    return [chunk for start, end in spans if (chunk := _trimmed(text, start, end))]


def _fixed_spans(length: int, size: int, overlap: int) -> list[tuple[int, int]]:
    step = size - overlap
    spans = []
    start = 0
    while True:
        spans.append((start, min(start + size, length)))
        if start + size >= length:
            return spans
        start += step


def _recursive_pieces(text: str, start: int, end: int, size: int, separators) -> list[tuple[int, int]]:
    """Split [start, end) into contiguous pieces no longer than `size`."""
    if end - start <= size:
        return [(start, end)]
    for index, sep in enumerate(separators):
        if text.find(sep, start, end) == -1:
            continue
        pieces = []
        piece_start = start
        position = text.find(sep, start, end)
        while position != -1:
            split_at = position + len(sep)  # separator stays attached to the preceding piece
            pieces.extend(_recursive_pieces(text, piece_start, split_at, size, separators[index + 1:]))
            piece_start = split_at
            position = text.find(sep, split_at, end)
        if piece_start < end:
            pieces.extend(_recursive_pieces(text, piece_start, end, size, separators[index + 1:]))
        return pieces
    # No separator left (e.g. one very long token): fall back to hard splits.
    return [(s, min(s + size, end)) for s in range(start, end, size)]


def _sentence_pieces(text: str) -> list[tuple[int, int]]:
    """Contiguous spans, one per sentence (trailing whitespace included)."""
    pieces = []
    start = 0
    for match in SENTENCE_END.finditer(text):
        pieces.append((start, match.end()))
        start = match.end()
    if start < len(text):
        pieces.append((start, len(text)))
    return pieces


def _merge(pieces: list[tuple[int, int]], size: int, overlap: int) -> list[tuple[int, int]]:
    """Greedily pack contiguous pieces into chunks of at most `size` characters.

    When a chunk is emitted, trailing pieces totalling at most `overlap` characters are
    carried into the next chunk. A single piece longer than `size` becomes its own chunk.
    """
    spans = []
    window: list[tuple[int, int]] = []
    for piece in pieces:
        if window and piece[1] - window[0][0] > size:
            spans.append((window[0][0], window[-1][1]))
            kept: list[tuple[int, int]] = []
            for previous in reversed(window):
                fits_overlap = window[-1][1] - previous[0] <= overlap
                fits_next = piece[1] - previous[0] <= size
                if not (fits_overlap and fits_next):
                    break
                kept.insert(0, previous)
            window = kept
        window.append(piece)
    if window:
        spans.append((window[0][0], window[-1][1]))
    return spans


def _trimmed(text: str, start: int, end: int) -> Chunk | None:
    segment = text[start:end]
    stripped = segment.strip()
    if not stripped:
        return None
    new_start = start + (len(segment) - len(segment.lstrip()))
    return Chunk(text=stripped, start=new_start, end=new_start + len(stripped))
