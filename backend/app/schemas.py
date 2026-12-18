"""Pydantic request/response models."""

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: int
    filename: str
    file_type: str
    size_bytes: int
    char_count: int
    created_at: str


class DocumentDetail(DocumentOut):
    text: str
