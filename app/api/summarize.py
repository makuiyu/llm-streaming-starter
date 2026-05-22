"""POST /api/summarize — streams a summary token-by-token over SSE."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api._sse import SSE_HEADERS, SSE_MEDIA_TYPE, stream_sse
from app.models import SummarizeRequest

router = APIRouter(tags=["summarize"])

_STYLE_HINT = {
    "concise": "Write a single-paragraph summary (3-4 sentences).",
    "bullet": "Write the summary as 4-6 concise bullet points.",
    "executive": "Write a 2-paragraph executive summary aimed at a decision maker.",
}


@router.post("/api/summarize")
async def summarize(body: SummarizeRequest) -> StreamingResponse:
    system = (
        "You are a precise summarization assistant. "
        "Capture the key points faithfully and avoid speculation."
    )
    user = f"{_STYLE_HINT[body.style]}\n\nTEXT:\n{body.text}"
    return StreamingResponse(
        stream_sse(system=system, user=user),
        media_type=SSE_MEDIA_TYPE,
        headers=SSE_HEADERS,
    )
