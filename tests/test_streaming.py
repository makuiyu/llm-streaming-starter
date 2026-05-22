"""SSE smoke tests using FastAPI's TestClient and a mocked LiteLLM."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(fake_litellm: dict[str, Any]) -> TestClient:  # noqa: ARG001 - fixture activates patches
    from app.main import app

    return TestClient(app)


def _parse_sse(body: str) -> list[str]:
    """Extract data payloads from an SSE response body."""
    events: list[str] = []
    for raw_event in body.split("\n\n"):
        data = ""
        for line in raw_event.splitlines():
            if line.startswith("data:"):
                data += line[5:].lstrip(" ")
        if data:
            events.append(data)
    return events


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "/" in body["model"]  # LiteLLM provider/model format


def test_summarize_streams_tokens(client: TestClient) -> None:
    r = client.post("/api/summarize", json={"text": "hello world", "style": "concise"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(r.text)
    # Per the mock: 4 tokens + 1 [DONE]
    assert events[-1] == "[DONE]"
    body_tokens = events[:-1]
    assert len(body_tokens) == 4
    assert "".join(body_tokens) == "Hello, world!"


def test_generate_marketing_streams(client: TestClient) -> None:
    r = client.post(
        "/api/generate-marketing",
        json={"product": "demo", "audience": "devs", "tone": "professional"},
    )
    assert r.status_code == 200
    events = _parse_sse(r.text)
    assert events[-1] == "[DONE]"
    assert "".join(events[:-1]) == "Hello, world!"


def test_translate_streams(client: TestClient) -> None:
    r = client.post("/api/translate", json={"text": "hello", "target_language": "Spanish"})
    assert r.status_code == 200
    events = _parse_sse(r.text)
    assert events[-1] == "[DONE]"
    assert "".join(events[:-1]) == "Hello, world!"


def test_summarize_validates_input(client: TestClient) -> None:
    r = client.post("/api/summarize", json={"text": "", "style": "concise"})
    assert r.status_code == 422


def test_static_index_served(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "llm-streaming-starter" in r.text.lower()
