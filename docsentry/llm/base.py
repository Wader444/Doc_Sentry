"""Abstract base class for all LLM providers.

All providers must implement the same async interface.
Application logic must depend on LLMProvider, NOT on any concrete provider.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from docsentry.llm.schemas import DocumentationContext, GeneratedDocumentation


class LLMProviderError(Exception):
    """Raised when an LLM provider fails after all retries are exhausted."""

    def __init__(self, provider: str, reason: str) -> None:
        self.provider = provider
        self.reason = reason
        super().__init__(f"[{provider}] {reason}")


class LLMProvider(ABC):
    """Abstract interface for all documentation generation providers.

    Implementations: MockProvider, GroqProvider, and future providers.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier for this provider, e.g. 'mock' or 'groq'."""
        ...

    @abstractmethod
    async def generate(self, context: DocumentationContext) -> GeneratedDocumentation:
        """Generate structured documentation for the supplied context.

        Args:
            context: All deterministic facts from Phase 1 about the changed symbol.

        Returns:
            Structured documentation conforming to GeneratedDocumentation schema.

        Raises:
            LLMProviderError: On any unrecoverable failure.
        """
        ...
