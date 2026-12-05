"""Provider factory — resolves provider name to concrete LLMProvider instance.

Keeps provider selection centralised. Routes must NOT import concrete providers
directly; they must call get_provider() instead.
"""
from __future__ import annotations

from docsentry.core import config
from docsentry.llm.base import LLMProvider


def get_provider(name: str | None = None) -> LLMProvider:
    """Return an LLMProvider instance for the given name.

    Args:
        name: Provider identifier. If None, reads LLM_PROVIDER from config.

    Returns:
        Concrete LLMProvider implementation.

    Raises:
        ValueError: If the provider name is not recognised.
    """
    provider_name = (name or config.LLM_PROVIDER).strip().lower()

    if provider_name == "mock":
        from docsentry.llm.mock_provider import MockProvider
        return MockProvider()

    if provider_name == "groq":
        from docsentry.llm.groq_provider import GroqProvider
        return GroqProvider()

    raise ValueError(
        f"Unknown LLM provider: '{provider_name}'. "
        "Supported: 'mock', 'groq'."
    )
