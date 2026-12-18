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
