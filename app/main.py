"""FastAPI entrypoint — mounts SSE routes and serves the static demo UI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import config as _config_module
from app.api import generate, summarize, translate
from app.models import HealthResponse
from app.services import cache

settings = _config_module.settings

logger = logging.getLogger(__name__)

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    logging.basicConfig(level=settings.log_level)
    logger.info(
        "starting llm-streaming-starter — model=%s cache=%s",
        settings.llm_model,
        settings.cache_enabled,
    )
    try:
        yield
    finally:
        await cache.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title="llm-streaming-starter",
        description=(
            "Multi-provider LLM streaming over SSE — DeepSeek, Claude, OpenAI, Gemini. "
            "Switch providers by changing the LLM_MODEL env var only."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(summarize.router)
    app.include_router(generate.router)
    app.include_router(translate.router)

    @app.get("/api/health", response_model=HealthResponse, tags=["meta"])
    async def health() -> HealthResponse:
        s = _config_module.settings
        return HealthResponse(model=s.llm_model, cache_enabled=s.cache_enabled)

    # Serve the vanilla HTML/CSS/JS demo at /
    if _STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(_STATIC_DIR), html=True), name="static")
    else:
        logger.warning("static dir not found at %s — UI will be unavailable", _STATIC_DIR)

    return app


app = create_app()
