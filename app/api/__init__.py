"""SSE endpoints — one router per use case."""

from app.api import generate, summarize, translate

__all__ = ["generate", "summarize", "translate"]
