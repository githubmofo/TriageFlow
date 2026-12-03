"""FastAPI application entrypoint with lifespan warmup, CORS, and APScheduler."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.dependencies import get_explainer
from api.routers import analytics, operations, scoring, telemetry
from api.scheduler import create_scheduler
from api.security import PostRateLimitMiddleware, SecurityHeadersMiddleware
from src.core.config_loader import get_settings
from src.core.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite schema, preload explainer artifacts, and run scheduler."""
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )

    init_db()
    get_explainer()

    scheduler = create_scheduler()
    scheduler.start()
    app.state.scheduler = scheduler
    try:
        yield
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)


app = FastAPI(
    title="TriageFlow API",
    version="1.0.0",
    description=(
        "Pre-dispatch order risk scoring, SHAP reason attribution, operational triage queue, "
        "and INR policy simulation service."
    ),
    lifespan=lifespan,
)

# shortcut: wildcard CORS for local Streamlit/demo access; restrict origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(PostRateLimitMiddleware, window_seconds=60, max_posts=60)

app.include_router(scoring.router)
app.include_router(operations.router)
app.include_router(analytics.router)
app.include_router(telemetry.router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "healthy"}
