"""Pydantic request/response models."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

ChunkingStrategy = Literal["fixed", "recursive", "sentence"]


class DocumentOut(BaseModel):
    id: int
    filename: str
    file_type: str
    size_bytes: int
    char_count: int
    created_at: str


class DocumentDetail(DocumentOut):
    text: str


class IndexCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    document_ids: list[int] | None = Field(default=None, description="Defaults to all documents")
    chunking_strategy: ChunkingStrategy = "recursive"
    chunk_size: int = Field(default=500, ge=20, le=20000)
    chunk_overlap: int = Field(default=50, ge=0)
    embedding_model: str = "all-MiniLM-L6-v2"

    @model_validator(mode="after")
    def overlap_smaller_than_size(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self


class IndexOut(BaseModel):
    id: int
    name: str
    chunking_strategy: str
    chunk_size: int
    chunk_overlap: int
    embedding_model: str
    document_ids: list[int]
    num_chunks: int
    build_seconds: float | None
    status: str
    error: str | None
    created_at: str


class ChunkOut(BaseModel):
    id: str
    document_id: int
    filename: str
    position: int
    text: str
    start_char: int
    end_char: int


SearchMethod = Literal["vector", "bm25", "hybrid"]


class SearchRequest(BaseModel):
    index_id: int
    query: str = Field(min_length=1, max_length=2000)
    method: SearchMethod = "vector"
    top_k: int = Field(default=5, ge=1, le=50)
    alpha: float = Field(default=0.5, ge=0.0, le=1.0, description="Hybrid weight of the vector score")


class SearchResult(BaseModel):
    rank: int
    chunk_id: str
    score: float
    vector_score: float | None
    bm25_score: float | None
    document_id: int
    filename: str
    position: int
    text: str
    start_char: int
    end_char: int


class SearchResponse(BaseModel):
    index_id: int
    query: str
    method: str
    top_k: int
    alpha: float | None
    latency_ms: float
    results: list[SearchResult]


class TestQueryIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    expected_phrases: list[str] = Field(default_factory=list)
    relevant_doc_ids: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def needs_a_relevance_label(self):
        self.expected_phrases = [p.strip() for p in self.expected_phrases if p.strip()]
        if not self.expected_phrases and not self.relevant_doc_ids:
            raise ValueError("Provide at least one expected phrase or relevant document id")
        return self


class TestQueryOut(TestQueryIn):
    id: int


class TestSetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    queries: list[TestQueryIn] = Field(default_factory=list)


class TestSetOut(BaseModel):
    id: int
    name: str
    created_at: str
    num_queries: int


class TestSetDetail(TestSetOut):
    queries: list[TestQueryOut]


class ExperimentCreate(BaseModel):
    index_id: int
    test_set_id: int
    method: SearchMethod = "vector"
    top_k: int = Field(default=5, ge=1, le=50)
    alpha: float = Field(default=0.5, ge=0.0, le=1.0)
    name: str | None = Field(default=None, max_length=150)


class ExperimentBatchCreate(BaseModel):
    """Run every combination of indexes x methods on one test set."""

    index_ids: list[int] = Field(min_length=1)
    methods: list[SearchMethod] = Field(min_length=1)
    test_set_id: int
    top_k: int = Field(default=5, ge=1, le=50)
    alpha: float = Field(default=0.5, ge=0.0, le=1.0)


class ExperimentOut(BaseModel):
    id: int
    name: str
    index_id: int
    test_set_id: int
    search_method: str
    top_k: int
    alpha: float | None
    metrics: dict
    created_at: str
    # configuration of the index, flattened for the dashboard
    index_name: str
    chunking_strategy: str
    chunk_size: int
    chunk_overlap: int
    embedding_model: str
    num_chunks: int
    test_set_name: str


class QueryResultOut(BaseModel):
    test_query_id: int
    query: str
    retrieved: list[dict]
    precision: float
    recall: float
    reciprocal_rank: float
    num_relevant: int
    latency_ms: float


class ExperimentDetail(ExperimentOut):
    results: list[QueryResultOut]
