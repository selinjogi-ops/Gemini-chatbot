"""HTTP route handlers for the student chatbot API."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.config import Settings, get_settings
from backend.schemas.chat import ChatRequest, ChatResponse
from backend.services.ai_provider import AIProviderError
from backend.services.chat_service import ChatLimitExceededError, ChatService, SchoolNotFoundError

router = APIRouter(prefix="/api", tags=["Chat"])


def get_chat_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ChatService:
    """Assemble ChatService using app-level provider and cache instances if configured."""
    ai_provider = getattr(request.app.state, "ai_provider", None)
    cache = getattr(request.app.state, "cache", None)
    return ChatService(settings=settings, ai_provider=ai_provider, cache=cache)


@router.post("/chat", response_model=ChatResponse, summary="Ask a school-specific question")
async def chat_endpoint(
    payload: ChatRequest,
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Handle a student's question against school-specific text data."""
    try:
        return await chat_service.answer_question(payload)
    except SchoolNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ChatLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except AIProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from exc
