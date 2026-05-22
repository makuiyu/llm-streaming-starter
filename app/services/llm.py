"""Unified async LLM client backed by LiteLLM.

LiteLLM routes to the configured provider based on the ``model`` argument
format (``<provider>/<model>``), letting us swap providers via env var alone.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import Any

import litellm

from app import config as _config_module

logger = logging.getLogger(__name__)


def _litellm_kwargs() -> dict[str, Any]:
    """Build LiteLLM kwargs, only including overrides that are explicitly set."""
    settings = _config_module.settings
    kwargs: dict[str, Any] = {"timeout": settings.llm_timeout}
    if settings.llm_api_key:
        kwargs["api_key"] = settings.llm_api_key
    if settings.llm_api_base:
        kwargs["api_base"] = settings.llm_api_base
    return kwargs


async def stream_completion(
    system: str,
    user: str,
    *,
    max_tokens: int | None = None,
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream tokens for a single chat completion.

    Yields raw text deltas (not SSE-framed) — the API layer is responsible
    for framing them as ``data: <token>\\n\\n``.
    """
    settings = _config_module.settings
    effective_model = model or settings.llm_model
    effective_max_tokens = max_tokens or settings.llm_max_tokens

    try:
        response = await litellm.acompletion(
            model=effective_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            stream=True,
            max_tokens=effective_max_tokens,
            **_litellm_kwargs(),
        )
        async for chunk in response:
            try:
                delta = chunk.choices[0].delta
                content = getattr(delta, "content", None)
            except (AttributeError, IndexError):
                continue
            if content:
                yield content
    except Exception as exc:  # noqa: BLE001 - surface upstream errors to the client
        logger.exception("LLM streaming failed")
        yield f"\n\n[LLM error: {exc}]"


async def complete(
    system: str,
    user: str,
    *,
    max_tokens: int | None = None,
    model: str | None = None,
) -> str | None:
    """Non-streaming completion — used internally for cache warm-ups / tests."""
    settings = _config_module.settings
    effective_model = model or settings.llm_model
    effective_max_tokens = max_tokens or settings.llm_max_tokens

    try:
        response = await litellm.acompletion(
            model=effective_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            stream=False,
            max_tokens=effective_max_tokens,
            **_litellm_kwargs(),
        )
        return str(response.choices[0].message.content)
    except Exception:  # noqa: BLE001
        logger.exception("LLM completion failed")
        return None
