"""POST /api/translate — streams a translation over SSE."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api._sse import SSE_HEADERS, SSE_MEDIA_TYPE, stream_sse
from app.models import TranslateRequest

router = APIRouter(tags=["translate"])


@router.post("/api/translate")
async def translate(body: TranslateRequest) -> StreamingResponse:
    system = (
        "You are a professional translator. "
        "Translate the user's text faithfully into the requested language, "
        "preserving meaning, tone, and formatting. Return ONLY the translation."
    )
    user = f"Target language: {body.target_language}\n\nTEXT:\n{body.text}"
    return StreamingResponse(
        stream_sse(system=system, user=user),
        media_type=SSE_MEDIA_TYPE,
        headers=SSE_HEADERS,
    )
