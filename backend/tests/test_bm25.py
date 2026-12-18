from app.services.bm25 import BM25Index, tokenize


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("The Quick brown-fox, and the DOG's bone!") == ["quick", "brown-fox", "dog's", "bone"]


def test_exact_keyword_ranks_first():
    index = BM25Index(["the cat sat on the mat", "product code XK-42 is discontinued", "dogs and cats"])
    scores = index.scores("XK-42")
    assert scores.argmax() == 1
    assert scores[0] == scores[2] == 0


def test_rare_terms_weigh_more_than_common_terms():
    docs = ["apple banana", "apple cherry", "apple durian", "banana"]
    scores = BM25Index(docs).scores("apple cherry")
    assert scores.argmax() == 1


def test_shorter_documents_score_higher_for_same_tf():
    docs = ["retrieval", "retrieval with many many other extra words in here", "noise"]
    scores = BM25Index(docs).scores("retrieval")
    assert scores[0] > scores[1] > 0


def test_unknown_query_and_empty_index():
    assert BM25Index(["hello world"]).scores("zebra").tolist() == [0.0]
    assert BM25Index([]).scores("anything").tolist() == []
