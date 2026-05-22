"""Shared test fixtures — disable Redis cache and stub LiteLLM by default."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import pytest

# Disable caching before importing the app so settings pick it up.
os.environ.setdefault("CACHE_ENABLED", "false")
os.environ.setdefault("LLM_MODEL", "deepseek/deepseek-chat")
os.environ.setdefault("LLM_API_KEY", "test-key")


class _FakeDelta:
    def __init__(self, content: str | None) -> None:
        self.content = content


class _FakeChoice:
    def __init__(self, content: str | None) -> None:
        self.delta = _FakeDelta(content)
        self.message = _FakeDelta(content)


class _FakeChunk:
    def __init__(self, content: str | None) -> None:
        self.choices = [_FakeChoice(content)]


class _FakeStream:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens

    def __aiter__(self) -> AsyncIterator[_FakeChunk]:
        async def gen() -> AsyncIterator[_FakeChunk]:
            for t in self._tokens:
                yield _FakeChunk(t)

        return gen()


class _FakeResponse:
    """Mimics the non-streaming LiteLLM response."""

    def __init__(self, content: str) -> None:
        self.choices = [_FakeChoice(content)]


@pytest.fixture
def fake_litellm(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Patch ``litellm.acompletion`` to return scripted output.

    Returns a dict with a ``calls`` list capturing every kwargs payload so
    tests can assert on ``model`` routing.
    """
    calls: list[dict[str, Any]] = []
    tokens = ["Hello", ", ", "world", "!"]

    async def fake_acompletion(**kwargs: Any) -> Any:
        calls.append(kwargs)
        if kwargs.get("stream"):
            return _FakeStream(tokens)
        return _FakeResponse("".join(tokens))

    import litellm

    monkeypatch.setattr(litellm, "acompletion", fake_acompletion)
    return {"calls": calls, "tokens": tokens}
