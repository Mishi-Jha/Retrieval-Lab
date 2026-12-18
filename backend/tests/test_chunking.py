import pytest

from app.services.chunking import STRATEGIES, chunk_text

TEXT = (
    "Retrieval augmented generation combines search with language models. "
    "It retrieves relevant passages before generating an answer!\n\n"
    "Chunking decides how documents are split. Small chunks are precise but lose context. "
    "Large chunks keep context but dilute the embedding? Overlap helps preserve boundaries.\n\n"
    "BM25 is a keyword ranking function. Dense retrieval uses embeddings. "
    "Hybrid search combines both signals for better recall."
)


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_chunks_match_source_offsets(strategy):
    chunks = chunk_text(TEXT, strategy, size=120, overlap=20)
    assert chunks
    for chunk in chunks:
        assert TEXT[chunk.start:chunk.end] == chunk.text
        assert chunk.text == chunk.text.strip()


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_chunks_cover_all_words(strategy):
    chunks = chunk_text(TEXT, strategy, size=120, overlap=0)
    covered = set()
    for chunk in chunks:
        covered.update(range(chunk.start, chunk.end))
    for index, char in enumerate(TEXT):
        if not char.isspace():
            assert index in covered, f"character {index} ({char!r}) missing for {strategy}"


@pytest.mark.parametrize("strategy", ["fixed", "recursive"])
def test_chunks_respect_size(strategy):
    for chunk in chunk_text(TEXT, strategy, size=100, overlap=10):
        assert len(chunk.text) <= 100


def test_fixed_overlap():
    text = "abcdefghij" * 5
    chunks = chunk_text(text, "fixed", size=20, overlap=5)
    assert [c.start for c in chunks] == [0, 15, 30]
    assert chunks[0].text[-5:] == chunks[1].text[:5]


def test_sentence_chunks_end_on_sentence_boundaries():
    for chunk in chunk_text(TEXT, "sentence", size=150, overlap=0):
        assert chunk.text[-1] in ".!?"


def test_sentence_overlap_repeats_whole_sentences():
    chunks = chunk_text(TEXT, "sentence", size=150, overlap=90)
    assert len(chunks) > 1
    assert any(chunks[i].start < chunks[i - 1].end for i in range(1, len(chunks)))


def test_recursive_prefers_paragraph_boundaries():
    chunks = chunk_text(TEXT, "recursive", size=200, overlap=0)
    assert not any("\n\n" in chunk.text for chunk in chunks)


def test_recursive_handles_long_tokens():
    text = "x" * 250
    chunks = chunk_text(text, "recursive", size=100, overlap=0)
    assert [len(c.text) for c in chunks] == [100, 100, 50]


def test_small_document_is_single_chunk():
    chunks = chunk_text("Short text.", "recursive", size=500, overlap=50)
    assert [c.text for c in chunks] == ["Short text."]


def test_empty_text():
    assert chunk_text("   ", "fixed", size=100) == []


@pytest.mark.parametrize(
    "strategy,size,overlap",
    [("unknown", 100, 0), ("fixed", 5, 0), ("fixed", 100, 100), ("fixed", 100, -1)],
)
def test_invalid_params(strategy, size, overlap):
    with pytest.raises(ValueError):
        chunk_text(TEXT, strategy, size=size, overlap=overlap)
