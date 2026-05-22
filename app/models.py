"""Pydantic v2 request / response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SummarizeRequest(BaseModel):
    """POST /api/summarize body."""

    text: str = Field(..., min_length=1, max_length=20000, description="Text to summarize.")
    style: Literal["concise", "bullet", "executive"] = "concise"


class MarketingRequest(BaseModel):
    """POST /api/generate-marketing body."""

    product: str = Field(..., min_length=1, max_length=200)
    audience: str = Field(..., min_length=1, max_length=200)
    tone: Literal["professional", "playful", "urgent", "friendly"] = "professional"


class TranslateRequest(BaseModel):
    """POST /api/translate body."""

    text: str = Field(..., min_length=1, max_length=10000)
    target_language: str = Field(..., min_length=2, max_length=40, examples=["Spanish", "中文"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    model: str
    cache_enabled: bool
