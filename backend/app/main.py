"""FastAPI application factory."""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings
from app.database import init_db
from app.routers import documents, experiments, indexes, search, test_sets
from app.services.chunking import STRATEGIES
from app.services.embeddings import SentenceTransformerEmbedder
from app.services.retrieval import SEARCH_METHODS, Retriever
from app.services.vector_store import VectorStore

logger = logging.getLogger("retrieval_lab")


def create_app(settings: Settings | None = None, embedder=None) -> FastAPI:
    """Create the app. `embedder` can be swapped (e.g. a fake in tests); it needs
    an `encode(model_name, texts, is_query=False) -> np.ndarray` method."""
    settings = settings or Settings()
    settings.ensure_dirs()
    init_db(settings.db_path)

    app = FastAPI(title="Retrieval Lab", version="0.1.0")
    app.state.settings = settings
    app.state.embedder = embedder or SentenceTransformerEmbedder()
    app.state.vector_store = VectorStore(settings.chroma_dir)
    app.state.retriever = Retriever(app.state.embedder, app.state.vector_store)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": f"Internal error: {exc}"})

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/options")
    def options() -> dict:
        """Choices the frontend offers when configuring indexes and searches."""
        return {
            "embedding_models": settings.embedding_models,
            "chunking_strategies": list(STRATEGIES),
            "search_methods": list(SEARCH_METHODS),
        }

    app.include_router(documents.router)
    app.include_router(indexes.router)
    app.include_router(search.router)
    app.include_router(test_sets.router)
    app.include_router(experiments.router)
    return app


app = create_app()
