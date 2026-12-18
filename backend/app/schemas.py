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
