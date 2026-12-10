"""Request and response schemas for the chat API."""

import re
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_SCHOOL_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


class ChatRequest(BaseModel):
    """Incoming student question payload sent to POST /api/chat."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "school_id": "RPGS001",
                "user_id": "STU101",
                "question": "What is the syllabus of Class 10?",
            }
        }
    )

    school_id: str = Field(..., description="Unique school identifier matching a .txt data file.")
    user_id: str = Field(..., min_length=1, max_length=64, description="Student or user identifier.")
    question: str = Field(..., min_length=1, max_length=2000, description="Question asked by the student.")

    @field_validator("school_id")
    @classmethod
    def validate_school_id(cls, value: str) -> str:
        """Normalize and restrict school_id to safe filename characters."""
        cleaned = value.strip()
        if not _SCHOOL_ID_PATTERN.match(cleaned):
            raise ValueError("school_id must be 1-32 characters using only letters, digits, '-' or '_'.")
        return cleaned

    @field_validator("user_id", "question")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        """Strip whitespace and reject blank strings."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class TokenUsage(BaseModel):
    """Token counts extracted from the AI provider response metadata."""

    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    thought_tokens: Optional[int] = None
    cached_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class EstimatedCost(BaseModel):
    """Estimated inference cost for the request based on token usage and configured rates."""

    usd: float = Field(..., description="Estimated cost in USD for this API response.")
    inr: float = Field(..., description="Approximate cost in INR using USD_TO_INR_RATE.")
    usd_to_inr_rate: float = Field(..., description="Conversion rate applied for INR estimate.")
    pricing_tier: str = Field(..., description="Pricing tier used (e.g., paid_standard or free).")


class ChatResponse(BaseModel):
    """Structured JSON response returned to the frontend."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "request_id": "req_8f3a1c2d9e4b",
                "school_id": "RPGS001",
                "question": "What is the syllabus of Class 10?",
                "answer": "For Class 10, the syllabus covers Mathematics, Science, Social Science, English, and Computer Applications.",
                "provider": "gemini",
                "model": "gemini-3.5-flash-lite",
                "cache_status": "MISS",
                "usage": {
                    "input_tokens": 642,
                    "output_tokens": 78,
                    "thought_tokens": 0,
                    "cached_tokens": 0,
                    "total_tokens": 720,
                },
                "estimated_cost": {
                    "usd": 0.000388,
                    "inr": 0.0359,
                    "usd_to_inr_rate": 92.55,
                    "pricing_tier": "paid_standard",
                },
            }
        }
    )

    request_id: str
    school_id: str
    question: str
    answer: str
    follow_ups: List[str] = Field(
        default_factory=list,
        description="Short follow-up questions strictly grounded in the provided school data.",
    )
    provider: str
    model: str
    cache_status: Literal["HIT", "MISS"]
    usage: Optional[TokenUsage] = None
    cached_original_usage: Optional[TokenUsage] = Field(
        default=None,
        description="Original token usage from when the cached answer was first generated (populated only on cache HIT).",
    )
    estimated_cost: Optional[EstimatedCost] = None
