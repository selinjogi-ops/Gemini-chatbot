"""Core chat orchestration service independent of HTTP and AI vendor details."""

from datetime import datetime, timezone
import hashlib
import re
import time
from typing import Dict, Optional, Tuple
import uuid

from backend.config import MODEL_PRICING_PER_1M, Settings
from backend.schemas.chat import ChatRequest, ChatResponse, EstimatedCost, TokenUsage
from backend.services.ai_provider import AIProvider, ResponseCache


class SchoolNotFoundError(FileNotFoundError):
    """Raised when no plain-text data file exists for the requested school_id."""


class ChatLimitExceededError(Exception):
    """Raised when a student exceeds the configured chatting limit."""


# In-memory fallback counter used only when Redis is unavailable: {key: (count, expires_at)}.
_FALLBACK_RATE_LIMITS: Dict[str, Tuple[int, float]] = {}


def normalize_question(question: str) -> str:
    """Normalize whitespace and casing so equivalent questions share cache keys."""
    return re.sub(r"\s+", " ", question.strip().lower())


def compute_cost_estimate(
    *,
    model: str,
    usage: Optional[TokenUsage],
    settings: Settings,
    cache_hit: bool = False,
) -> Optional[EstimatedCost]:
    """Compute estimated USD and INR cost from actual SDK token counts.

    Returns None if token counts or model pricing are unavailable so values
    are never fabricated. Cache hits do not invoke Gemini and cost $0.00.
    """
    if cache_hit:
        return EstimatedCost(
            usd=0.0,
            inr=0.0,
            usd_to_inr_rate=settings.usd_to_inr_rate,
            pricing_tier=settings.gemini_pricing_tier,
        )

    if usage is None:
        return None

    if settings.gemini_pricing_tier == "free":
        return EstimatedCost(
            usd=0.0,
            inr=0.0,
            usd_to_inr_rate=settings.usd_to_inr_rate,
            pricing_tier="free",
        )

    pricing = MODEL_PRICING_PER_1M.get(model)
    if pricing is None:
        return None

    input_tokens = usage.input_tokens
    output_tokens = usage.output_tokens
    if input_tokens is None or output_tokens is None:
        return None

    # Output pricing includes thinking tokens when present on total_thought_tokens.
    thought_tokens = usage.thought_tokens or 0
    billable_output_tokens = output_tokens + thought_tokens

    input_rate, output_rate = pricing
    usd_cost = ((input_tokens * input_rate) + (billable_output_tokens * output_rate)) / 1_000_000
    inr_cost = usd_cost * settings.usd_to_inr_rate

    return EstimatedCost(
        usd=round(usd_cost, 8),
        inr=round(inr_cost, 6),
        usd_to_inr_rate=settings.usd_to_inr_rate,
        pricing_tier=settings.gemini_pricing_tier,
    )


class ChatService:
    """Coordinates school text loading, caching, and AI answer generation."""

    def __init__(
        self,
        *,
        settings: Settings,
        ai_provider: Optional[AIProvider] = None,
        cache: Optional[ResponseCache] = None,
    ) -> None:
        self._settings = settings
        self._ai_provider = ai_provider
        self._cache = cache

    def load_school_context(self, school_id: str) -> Tuple[str, str]:
        """Read <school_id>.txt and return (text_content, content_sha256_prefix).

        Including the file hash in the cache key automatically invalidates stale
        cached responses whenever the school's text file is updated.
        """
        base_dir = self._settings.schools_data_dir.resolve()
        file_path = (base_dir / f"{school_id}.txt").resolve()

        if file_path.parent != base_dir or not file_path.is_file():
            raise SchoolNotFoundError(f"No data file found for school_id '{school_id}'.")

        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            raise SchoolNotFoundError(f"Data file for school_id '{school_id}' is empty.")

        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        return content, content_hash

    def build_cache_key(self, *, school_id: str, content_hash: str, question: str) -> str:
        """Build a school-isolated, content-versioned cache key for a question."""
        normalized = normalize_question(question)
        question_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        return f"chat:{school_id}:{self._settings.gemini_model}:{content_hash}:{question_hash}"

    async def enforce_chat_limit(self, *, school_id: str, user_id: str) -> None:
        """Enforce the configured per-user chatting limit using Redis with memory fallback."""
        limit_key = f"ratelimit:{school_id}:{user_id}"
        max_messages = self._settings.chat_limit_max_messages
        window_seconds = self._settings.chat_limit_window_seconds

        count: Optional[int] = None
        if self._cache is not None and hasattr(self._cache, "increment_counter"):
            count = await self._cache.increment_counter(limit_key, window_seconds)

        if count is None:
            now = time.monotonic()
            prev_count, expires_at = _FALLBACK_RATE_LIMITS.get(limit_key, (0, now + window_seconds))
            if now >= expires_at:
                count = 1
                expires_at = now + window_seconds
            else:
                count = prev_count + 1
            _FALLBACK_RATE_LIMITS[limit_key] = (count, expires_at)

        if count > max_messages:
            raise ChatLimitExceededError(
                f"Chat limit reached ({max_messages} messages). Please try again later."
            )

    async def answer_question(self, payload: ChatRequest) -> ChatResponse:
        """Process a student's question end-to-end and return a structured response."""
        request_id = f"req_{uuid.uuid4().hex[:12]}"
        await self.enforce_chat_limit(school_id=payload.school_id, user_id=payload.user_id)
        school_context, content_hash = self.load_school_context(payload.school_id)
        cache_key = self.build_cache_key(
            school_id=payload.school_id,
            content_hash=content_hash,
            question=payload.question,
        )

        if self._cache is not None:
            cached = await self._cache.get(cache_key)
            if cached is not None:
                original_usage = TokenUsage(**cached["usage"]) if cached.get("usage") else None
                cached_model = cached.get("model", self._settings.gemini_model)
                return ChatResponse(
                    request_id=request_id,
                    school_id=payload.school_id,
                    question=payload.question,
                    answer=cached["answer"],
                    follow_ups=list(cached.get("follow_ups") or []),
                    provider=cached.get("provider", "gemini"),
                    model=cached_model,
                    cache_status="HIT",
                    usage=None,
                    cached_original_usage=original_usage,
                    estimated_cost=compute_cost_estimate(
                        model=cached_model,
                        usage=None,
                        settings=self._settings,
                        cache_hit=True,
                    ),
                )

        if self._ai_provider is None:
            return ChatResponse(
                request_id=request_id,
                school_id=payload.school_id,
                question=payload.question,
                answer=(
                    f"[Stage 1 Core Backend Check] Loaded school data for '{payload.school_id}' "
                    f"({len(school_context)} characters). Gemini AI and Redis cache will be wired in Stage 2."
                ),
                provider="unconfigured",
                model=self._settings.gemini_model,
                cache_status="MISS",
                usage=None,
                estimated_cost=None,
            )

        ai_result = await self._ai_provider.generate_answer(
            school_id=payload.school_id,
            school_context=school_context,
            question=payload.question,
        )

        cost_estimate = compute_cost_estimate(
            model=ai_result.model,
            usage=ai_result.usage,
            settings=self._settings,
            cache_hit=False,
        )

        if self._cache is not None:
            await self._cache.set(
                cache_key,
                {
                    "answer": ai_result.answer,
                    "follow_ups": ai_result.follow_ups,
                    "provider": ai_result.provider,
                    "model": ai_result.model,
                    "usage": ai_result.usage.model_dump() if ai_result.usage else None,
                    "cached_at": datetime.now(timezone.utc).isoformat(),
                },
                self._settings.cache_ttl_seconds,
            )

        return ChatResponse(
            request_id=request_id,
            school_id=payload.school_id,
            question=payload.question,
            answer=ai_result.answer,
            follow_ups=ai_result.follow_ups,
            provider=ai_result.provider,
            model=ai_result.model,
            cache_status="MISS",
            usage=ai_result.usage,
            estimated_cost=cost_estimate,
        )
