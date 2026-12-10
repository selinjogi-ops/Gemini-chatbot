"""Provider-independent interfaces and exceptions for AI generation and caching."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from backend.schemas.chat import TokenUsage


class AIProviderError(Exception):
    """Base exception for AI provider failures with a safe client-facing message."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class AIProviderConfigError(AIProviderError):
    """Raised when the AI provider credentials or configuration are missing or invalid."""

    def __init__(self, message: str = "AI service configuration or credentials error.") -> None:
        super().__init__(message, status_code=503)


class AIProviderRateLimitError(AIProviderError):
    """Raised when the AI provider rejects requests due to quota or rate limits."""

    def __init__(self, message: str = "AI service rate limit exceeded. Please try again shortly.") -> None:
        super().__init__(message, status_code=429)


class AIProviderUnavailableError(AIProviderError):
    """Raised when the AI provider cannot be reached or returns an upstream failure."""

    def __init__(self, message: str = "AI service is temporarily unavailable.") -> None:
        super().__init__(message, status_code=502)


@dataclass(frozen=True)
class AIProviderResult:
    """Normalized output returned by any AI provider implementation."""

    answer: str
    provider: str
    model: str
    follow_ups: List[str] = field(default_factory=list)
    usage: Optional[TokenUsage] = None


class AIProvider(ABC):
    """Abstract interface allowing AI providers to be swapped without changing endpoints."""

    provider_name: str

    @abstractmethod
    async def generate_answer(
        self,
        *,
        school_id: str,
        school_context: str,
        question: str,
    ) -> AIProviderResult:
        """Generate an answer grounded strictly in the provided school context."""


class ResponseCache(Protocol):
    """Minimal async cache contract implemented by the Redis cache layer."""

    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Return a cached JSON payload or None on cache miss or error."""

    async def set(self, key: str, value: Dict[str, Any], ttl_seconds: int) -> None:
        """Store a JSON-serializable payload with a TTL in seconds."""

    async def increment_counter(self, key: str, window_seconds: int) -> Optional[int]:
        """Increment a rate-limit counter for the given window, or None if unavailable."""
