"""Verify the ``LLM_MODEL`` env var alone switches the provider passed to LiteLLM."""

from __future__ import annotations

import importlib
from typing import Any

import pytest


@pytest.mark.parametrize(
    "model",
    [
        "deepseek/deepseek-chat",
        "anthropic/claude-haiku-4-5-20251001",
        "openai/gpt-4o-mini",
        "gemini/gemini-1.5-flash",
    ],
)
async def test_env_var_switches_provider(
    monkeypatch: pytest.MonkeyPatch,
    fake_litellm: dict[str, Any],
    model: str,
) -> None:
    """Setting LLM_MODEL must route to the matching provider with zero code changes."""
    monkeypatch.setenv("LLM_MODEL", model)

    # Force re-import so pydantic-settings re-reads env.
    from app import config as cfg_module

    importlib.reload(cfg_module)
    from app.services import llm as llm_module

    importlib.reload(llm_module)

    # Collect streamed tokens.
    chunks: list[str] = []
    async for tok in llm_module.stream_completion("sys", "user"):
        chunks.append(tok)

    assert "".join(chunks) == "Hello, world!"
    assert fake_litellm["calls"], "litellm.acompletion was never called"
    last = fake_litellm["calls"][-1]
    assert last["model"] == model, f"expected model={model}, got {last['model']}"
    assert last["stream"] is True
    assert last["messages"][0] == {"role": "system", "content": "sys"}
    assert last["messages"][1] == {"role": "user", "content": "user"}


async def test_complete_helper_uses_configured_model(
    monkeypatch: pytest.MonkeyPatch,
    fake_litellm: dict[str, Any],
) -> None:
    """Non-streaming ``complete`` should also honour ``LLM_MODEL``."""
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")

    from app import config as cfg_module

    importlib.reload(cfg_module)
    from app.services import llm as llm_module

    importlib.reload(llm_module)

    result = await llm_module.complete("sys", "user")

    assert result == "Hello, world!"
    last = fake_litellm["calls"][-1]
    assert last["model"] == "openai/gpt-4o-mini"
    assert last["stream"] is False
