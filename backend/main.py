"""FastAPI application entry point for the Simple Gemini Chatbot."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.chat import router as chat_router
from backend.cache.redis_cache import RedisCache
from backend.config import get_settings
from backend.services.gemini_service import GeminiService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and clean up Gemini provider and Redis cache."""
    settings = get_settings()
    cache = RedisCache(settings.redis_url)
    await cache.ping()

    app.state.ai_provider = GeminiService(settings=settings)
    app.state.cache = cache
    try:
        yield
    finally:
        await cache.close()


app = FastAPI(
    title="Simple Gemini Chatbot API",
    description="Minimal FastAPI backend for school-specific Q&A using Gemini and Redis.",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow the standalone HTML/JS frontend to call the backend independently.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(chat_router)


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """Return basic service status without exposing sensitive configuration."""
    settings = get_settings()
    return {
        "status": "ok",
        "model": settings.gemini_model,
    }
