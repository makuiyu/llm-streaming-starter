"""POST /api/generate-marketing — streams marketing copy over SSE."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api._sse import SSE_HEADERS, SSE_MEDIA_TYPE, stream_sse
from app.models import MarketingRequest

router = APIRouter(tags=["generate"])


@router.post("/api/generate-marketing")
async def generate_marketing(body: MarketingRequest) -> StreamingResponse:
    system = (
        "You are a senior marketing copywriter. "
        "Deliver punchy, benefit-led copy tuned to the requested tone. "
        "Output: a headline, three bullet benefits, and a one-line call to action."
    )
    user = (
        f"Product: {body.product}\n"
        f"Audience: {body.audience}\n"
        f"Tone: {body.tone}\n\n"
        "Write the marketing copy now."
    )
    return StreamingResponse(
        stream_sse(system=system, user=user),
        media_type=SSE_MEDIA_TYPE,
        headers=SSE_HEADERS,
    )
