"""Okapi BM25 keyword ranking."""

import math
import re
from collections import Counter

import numpy as np

STOPWORDS = frozenset(
    "a an and are as at be but by for from has have how i in is it its of on or that the "
    "their there these this to was were what when where which who why will with you your".split()
)
TOKEN = re.compile(r"[a-z0-9]+(?:['\-][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


class BM25Index:
    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.term_freqs = [Counter(tokenize(t)) for t in texts]
        self.doc_lengths = np.array([sum(tf.values()) for tf in self.term_freqs], dtype=np.float32)
        self.avg_length = float(self.doc_lengths.mean()) if len(texts) else 0.0
        doc_freq = Counter(term for tf in self.term_freqs for term in tf)
        n = len(texts)
        # BM25+ style IDF that is never negative, even for very common terms.
        self.idf = {term: math.log(1 + (n - df + 0.5) / (df + 0.5)) for term, df in doc_freq.items()}

    def scores(self, query: str) -> np.ndarray:
        """BM25 score for every document, in input order."""
        result = np.zeros(len(self.term_freqs), dtype=np.float32)
        if not self.avg_length:
            return result
        length_norm = self.k1 * (1 - self.b + self.b * self.doc_lengths / self.avg_length)
        for term in set(tokenize(query)):
            idf = self.idf.get(term)
            if idf is None:
                continue
            tf = np.array([doc_tf.get(term, 0) for doc_tf in self.term_freqs], dtype=np.float32)
            result += idf * tf * (self.k1 + 1) / (tf + length_norm)
        return result
