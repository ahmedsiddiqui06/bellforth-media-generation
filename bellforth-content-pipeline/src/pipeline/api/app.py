"""FastAPI application: REST bridge between the pipeline's SQLAlchemy models
and the Next.js review dashboard.

No schema duplication -- every response schema in ``pipeline.api.schemas``
mirrors ``pipeline.db.models`` directly, and every route reads/writes
through the existing session factory / ORM models.

Run locally with:

    uv run uvicorn pipeline.api.app:app --reload --port 8000
"""

from __future__ import annotations

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from pipeline.api.routers import competitor_posts, decks, generated_posts, pipeline, stats

logger = structlog.get_logger(__name__)

app = FastAPI(
    title="Bellforth Content Pipeline API",
    description="REST bridge for the Bellforth content review dashboard.",
    version="0.1.0",
)

# The Next.js dev server's default origin. Add a deployed frontend origin
# here (or make this env-driven) before shipping past local dev.
_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(decks.router)
app.include_router(competitor_posts.router)
app.include_router(generated_posts.router)
app.include_router(pipeline.router)
app.include_router(stats.router)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
