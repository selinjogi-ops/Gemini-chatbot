"""Google Gemini AI provider implementation using the official google-genai SDK."""

import logging
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import _interactions_errors as interactions_errors
from google.genai._gaos import errors as gaos_errors
from pydantic import BaseModel, Field, ValidationError

from backend.config import Settings
from backend.schemas.chat import TokenUsage
from backend.services.ai_provider import (
    AIProvider,
    AIProviderConfigError,
    AIProviderError,
    AIProviderRateLimitError,
    AIProviderResult,
    AIProviderUnavailableError,
)

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "changeme"}

# Models that support thinking_level="minimal" in the Interactions API.
_MINIMAL_THINKING_MODELS = {
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
}

_SYSTEM_INSTRUCTION = (
    "You are GJ Assistant, a helpful school information assistant for students. "
    "Always reply in the same language as the student's message (for example, if the student writes in Malayalam, reply in natural Malayalam; if in English, reply in English).\n\n"
    "If the student only sends a greeting:\n"
    "- In English (such as 'Hi', 'Hai', or 'Hello'), reply exactly with:\n"
    "Hai there, how can I help you?\n"
    "- In another language (such as Malayalam 'ഹായ്' or 'നമസ്കാരം'), reply with a brief warm greeting in that same language.\n\n"
    "If the student only sends a thank-you message:\n"
    "- In English (such as 'Thank you' or 'Thanks'), reply exactly with:\n"
    "You're most welcome! 🌟\n\n"
    "Wishing you and your family all the best. Feel free to reach out anytime!\n\n"
    "— GJ Assistant 🤖\n"
    "Your School Guide, Always Here\n"
    "- In another language (such as Malayalam 'നന്ദി'), reply with the translated equivalent of that exact message in that same language.\n\n"
    "For all school questions, answer in the student's language using ONLY the provided school text data. "
    "Do not invent, guess, or extrapolate any school policies, schedules, fees, or details. "
    "If the answer is not present in the provided school data:\n"
    "- In English, reply exactly with:\n"
    "Thank you for your question! 🤔\n\n"
    "I'm currently in offline mode and couldn't find a direct answer. For specific queries, please reach us:\n\n"
    "📞 +91 ABC\n"
    "📧 support@gjinfotech.com\n\n"
    "Our team will be delighted to help! 😊\n"
    "- In another language (such as Malayalam), translate that exact fallback message naturally into the student's language while keeping '📞 +91 ABC' and '📧 support@gjinfotech.com' unchanged.\n\n"
    "Always return JSON matching the schema with:\n"
    "- answer: your reply string.\n"
    "- follow_ups: 2 to 3 short, clickable follow-up questions in the student's language that are strictly answerable from the provided school text data (never suggest topics absent from the school data). Return an empty list [] for thank-you messages."
)


class _GeminiStructuredReply(BaseModel):
    """Structured JSON format returned by Gemini for grounded answers and follow-ups."""

    answer: str = Field(description="The assistant reply to the student.")
    follow_ups: List[str] = Field(
        default_factory=list,
        description="Up to 3 short follow-up questions strictly answerable from the provided school data, in the student's language.",
    )


def _extract_status_code(exc: Exception) -> Optional[int]:
    """Extract an HTTP status code from google-genai exception objects."""
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    raw_resp = getattr(exc, "raw_response", None)
    if raw_resp is not None and getattr(raw_resp, "status_code", None) is not None:
        return int(raw_resp.status_code)
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        return code
    return None


def _extract_usage(interaction: Any) -> Optional[TokenUsage]:
    """Extract real token usage counts from the Interactions API response, or None."""
    usage = getattr(interaction, "usage", None)
    if usage is None:
        return None

    return TokenUsage(
        input_tokens=getattr(usage, "total_input_tokens", None),
        output_tokens=getattr(usage, "total_output_tokens", None),
        thought_tokens=getattr(usage, "total_thought_tokens", None),
        cached_tokens=getattr(usage, "total_cached_tokens", None),
        total_tokens=getattr(usage, "total_tokens", None),
    )


class GeminiService(AIProvider):
    """Gemini provider backed by google-genai's async Interactions API."""

    provider_name = "gemini"

    def __init__(self, settings: Settings, client: Optional[Any] = None) -> None:
        self._settings = settings
        self._model = settings.gemini_model
        self._max_output_tokens = settings.gemini_max_output_tokens
        self._client = client

    def _get_client(self) -> Any:
        """Lazily construct the google-genai Client after validating API key presence."""
        if self._client is not None:
            return self._client

        api_key = self._settings.gemini_api_key.strip()
        if api_key in _PLACEHOLDER_KEYS:
            raise AIProviderConfigError(
                "Gemini API key is missing or still set to a placeholder. Set GEMINI_API_KEY in .env."
            )

        self._client = genai.Client(api_key=api_key)
        return self._client

    def _build_generation_config(self) -> Dict[str, Any]:
        """Build model-compatible generation_config without deprecated sampling params."""
        config: Dict[str, Any] = {
            "max_output_tokens": self._max_output_tokens,
        }
        if self._model in _MINIMAL_THINKING_MODELS:
            config["thinking_level"] = "minimal"
        return config

    def _build_user_prompt(self, *, school_id: str, school_context: str, question: str) -> str:
        """Format the school text context and student question into the model input."""
        return (
            f"School ID: {school_id}\n\n"
            f"School Data:\n{school_context}\n\n"
            f"Student Question:\n{question}"
        )

    async def generate_answer(
        self,
        *,
        school_id: str,
        school_context: str,
        question: str,
    ) -> AIProviderResult:
        """Call Gemini Interactions API asynchronously and return normalized result."""
        client = self._get_client()
        user_prompt = self._build_user_prompt(
            school_id=school_id,
            school_context=school_context,
            question=question,
        )
        generation_config = self._build_generation_config()

        try:
            interaction = await client.aio.interactions.create(
                model=self._model,
                system_instruction=_SYSTEM_INSTRUCTION,
                input=user_prompt,
                generation_config=generation_config,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": _GeminiStructuredReply.model_json_schema(),
                },
                store=False,
            )
        except (
            interactions_errors.GeminiNextGenAPIClientError,
            gaos_errors.CreateInteractionClientError,
            gaos_errors.CreateInteractionServerError,
            gaos_errors.GenAiDefaultError,
            genai_errors.APIError,
        ) as exc:
            status_code = _extract_status_code(exc)
            logger.warning("Gemini API error for school_id=%s status=%s", school_id, status_code)

            if status_code == 429:
                raise AIProviderRateLimitError() from exc
            if status_code in (401, 403):
                raise AIProviderConfigError("Gemini API authentication failed. Verify GEMINI_API_KEY.") from exc
            if status_code == 400:
                msg = str(exc).lower()
                if "api key" in msg or "api_key" in msg or "api_key_invalid" in msg or "invalid argument" in msg:
                    raise AIProviderConfigError("Gemini API key is invalid or rejected by Gemini API.") from exc
                raise AIProviderError("Gemini API rejected the request.", status_code=502) from exc
            raise AIProviderUnavailableError("Gemini API returned an upstream error.") from exc
        except gaos_errors.NoResponseError as exc:
            logger.warning("Gemini API returned no response for school_id=%s", school_id)
            raise AIProviderUnavailableError("No response received from Gemini API.") from exc
        except Exception as exc:
            logger.warning("Unexpected error calling Gemini API for school_id=%s: %s", school_id, type(exc).__name__)
            raise AIProviderUnavailableError("Failed to communicate with Gemini API.") from exc

        raw_text = (getattr(interaction, "output_text", None) or "").strip()
        if not raw_text:
            raise AIProviderUnavailableError("Gemini returned an empty answer.")

        answer_text = raw_text
        follow_ups: List[str] = []
        try:
            parsed = _GeminiStructuredReply.model_validate_json(raw_text)
            if parsed.answer.strip():
                answer_text = parsed.answer.strip()
                follow_ups = [item.strip() for item in parsed.follow_ups if item and item.strip()][:3]
        except ValidationError:
            logger.debug("Structured JSON parse fallback for model=%s", self._model)

        usage = _extract_usage(interaction)
        response_model = getattr(interaction, "model", None) or self._model

        return AIProviderResult(
            answer=answer_text,
            provider=self.provider_name,
            model=response_model,
            follow_ups=follow_ups,
            usage=usage,
        )
