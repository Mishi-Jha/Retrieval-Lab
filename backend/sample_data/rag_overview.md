# Retrieval-Augmented Generation: An Overview

Retrieval-augmented generation (RAG) connects a language model to an external knowledge base. Instead of relying only on what the model memorised during training, the system first retrieves passages that are relevant to the user's question and then asks the model to answer using those passages as context.

## Why RAG systems fail

Most wrong answers from a RAG system are not caused by the language model. They are caused by **retrieval failures**: the passage that contains the answer was never shown to the model.

Common causes include:

- **Poor chunking.** If a document is split in the wrong place, the answer can be cut in half so that no single chunk contains it.
- **Vocabulary mismatch.** The user asks about "car repairs" but the document only says "vehicle maintenance". Keyword search misses the match.
- **Exact identifiers.** Product codes, error numbers and names are hard for embedding models, which focus on meaning rather than exact strings.
- **Too few results.** With a small top-k, a relevant passage ranked sixth is silently dropped.

## Chunking strategies

Fixed-size chunking cuts the text every N characters. It is simple and fast but ignores sentence boundaries. Recursive chunking tries paragraph breaks first, then line breaks, then sentences, and only cuts words as a last resort. Sentence-based chunking groups complete sentences together until a size limit is reached.

Chunk overlap repeats the end of one chunk at the start of the next, which reduces the chance that an answer falls exactly on a boundary. The trade-off is a larger index and more duplicated results.

## Evaluating retrieval

Retrieval quality should be measured separately from answer quality. Precision at k is the fraction of the top k results that are relevant. Recall at k is the fraction of all relevant passages that appear in the top k. Mean reciprocal rank rewards systems that place the first relevant passage near the top of the list. Latency matters too: a retriever that takes two seconds per query is rarely acceptable in an interactive product.
