"""Shared SSE framing + cache-aware streaming helper.

Wire format (per the project README):
    data: <token>\\n\\n     -- one frame per token / chunk
    data: [DONE]\\n\\n      -- terminator
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from app import config as _config_module
from app.services import cache, llm


def _sse(data: str) -> str:
    """Frame a single payload as an SSE ``data:`` event.

    We escape embedded newlines so multi-line tokens stay in one event
    (SSE treats a bare ``\\n`` as a field separator).
    """
    safe = data.replace("\r\n", "\n").replace("\n", "\\n")
    return f"data: {safe}\n\n"


async def stream_sse(
    *,
    system: str,
    user: str,
    cache_key_prompt: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream tokens to the client as SSE frames, with a Redis cache layer.

    - Cache hit: emit cached text as a single chunk, then ``[DONE]``.
    - Cache miss: stream from LiteLLM token-by-token; on completion, store
      the assembled text under the cache key.
    """
    key_prompt = cache_key_prompt if cache_key_prompt is not None else f"{system}\n\n{user}"
    model = _config_module.settings.llm_model

    cached = await cache.get(key_prompt, model)
    if cached is not None:
        yield _sse(cached)
        yield "data: [DONE]\n\n"
        return

    buffer: list[str] = []
    async for token in llm.stream_completion(system, user):
        buffer.append(token)
        yield _sse(token)

    full = "".join(buffer).strip()
    if full and not full.startswith("[LLM error"):
        await cache.set(key_prompt, model, full)

    yield "data: [DONE]\n\n"


SSE_MEDIA_TYPE = "text/event-stream"
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # disable nginx buffering, if any
}
