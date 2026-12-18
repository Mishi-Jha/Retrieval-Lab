"""Application settings, read from environment variables with sensible defaults."""

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Embedding models offered in the UI. Any Sentence Transformers model name works.
DEFAULT_EMBEDDING_MODELS = [
    "all-MiniLM-L6-v2",
    "multi-qa-MiniLM-L6-cos-v1",
    "BAAI/bge-small-en-v1.5",
]


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("RL_DATA_DIR", DEFAULT_DATA_DIR)))
    max_upload_mb: int = int(os.getenv("RL_MAX_UPLOAD_MB", "20"))
    embedding_models: list[str] = field(default_factory=lambda: list(DEFAULT_EMBEDDING_MODELS))
    cors_origins: list[str] = field(
        default_factory=lambda: os.getenv(
            "RL_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
    )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "retrieval_lab.db"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.chroma_dir, self.upload_dir):
            path.mkdir(parents=True, exist_ok=True)
