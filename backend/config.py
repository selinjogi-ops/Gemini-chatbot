"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
from typing import Dict, Tuple

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Verified Paid Tier (Standard) USD pricing per 1,000,000 tokens: (input, output)
# Source: Google Gemini Developer API official pricing documentation.
MODEL_PRICING_PER_1M: Dict[str, Tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-3.6-flash": (0.75, 3.75),
    "gemini-3.8-flash": (0.75, 3.75),
}


def _get_int_env(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc
    if value < minimum:
        raise ValueError(f"Environment variable {name} must be >= {minimum}, got {value}.")
    return value


def _get_float_env(name: str, default: float, minimum: float = 0.0) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a number, got {raw!r}.") from exc
    if value <= minimum:
        raise ValueError(f"Environment variable {name} must be > {minimum}, got {value}.")
    return value


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the chatbot backend."""

    gemini_api_key: str
    gemini_model: str
    gemini_max_output_tokens: int
    redis_url: str
    cache_ttl_seconds: int
    usd_to_inr_rate: float
    gemini_pricing_tier: str
    chat_limit_max_messages: int
    chat_limit_window_seconds: int
    schools_data_dir: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from environment variables."""
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        gemini_max_output_tokens=_get_int_env("GEMINI_MAX_OUTPUT_TOKENS", 1024, minimum=1),
        redis_url=os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0").strip() or "redis://127.0.0.1:6379/0",
        cache_ttl_seconds=_get_int_env("CACHE_TTL_SECONDS", 3600, minimum=1),
        usd_to_inr_rate=_get_float_env("USD_TO_INR_RATE", 92.55, minimum=0.0),
        gemini_pricing_tier=os.getenv("GEMINI_PRICING_TIER", "paid_standard").strip().lower() or "paid_standard",
        chat_limit_max_messages=_get_int_env("CHAT_LIMIT_MAX_MESSAGES", 20, minimum=1),
        chat_limit_window_seconds=_get_int_env("CHAT_LIMIT_WINDOW_SECONDS", 3600, minimum=1),
        schools_data_dir=Path(__file__).resolve().parent / "data" / "schools",
    )
