"""GroqProvider — real LLM provider backed by the Groq API.

Reads credentials from environment configuration (never from source code).

Error handling:
- AuthenticationError → raises LLMProviderError immediately (no retry).
- RateLimitError, APITimeoutError, APIConnectionError → retry with backoff.
- Malformed JSON response → raises LLMProviderError.
- Exceeded max retries → raises LLMProviderError.
"""
from __future__ import annotations

import asyncio
import json
import logging

from docsentry.core import config
from docsentry.llm.base import LLMProvider, LLMProviderError
from docsentry.llm.prompts import build_system_prompt, build_user_prompt
from docsentry.llm.schemas import (
    DocumentationContext,
    GeneratedDocumentation,
    GeneratedParameter,
)

logger = logging.getLogger(__name__)


class GroqProvider(LLMProvider):
    """Production LLM provider using the Groq API."""

    @property
    def name(self) -> str:
        return "groq"

    async def generate(self, context: DocumentationContext) -> GeneratedDocumentation:
        """Call the Groq API and parse the structured JSON response."""
        try:
            from groq import AsyncGroq, AuthenticationError, RateLimitError
        except ImportError as exc:
            raise LLMProviderError("groq", "groq package not installed") from exc

        api_key = config.GROQ_API_KEY
        if not api_key:
            raise LLMProviderError("groq", "GROQ_API_KEY is not set in environment")

        async with AsyncGroq(api_key=api_key, max_retries=0) as client:
            return await self._request(client, context, AuthenticationError, RateLimitError)

    async def _request(self, client, context, AuthenticationError, RateLimitError):
        system_prompt = build_system_prompt()
        user_prompt = build_user_prompt(context)

        last_exc: Exception | None = None
        for attempt in range(config.LLM_MAX_RETRIES + 1):
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=config.GROQ_MODEL,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        response_format={"type": "json_object"},
                        temperature=0.1,  # Low temperature for deterministic adherence
                    ),
                    timeout=config.LLM_TIMEOUT,
                )
                raw = response.choices[0].message.content or ""
                return _parse_response(raw, context, config.GROQ_MODEL)

            except AuthenticationError as exc:
                # Auth errors are permanent — do not retry
                raise LLMProviderError("groq", f"Authentication failed: {exc}") from exc

            except RateLimitError as exc:
                last_exc = exc
                if attempt < config.LLM_MAX_RETRIES:
                    wait = 2 ** attempt  # exponential backoff: 1s, 2s
                    logger.warning("Groq rate limit hit — retry %d/%d in %ds", attempt + 1, config.LLM_MAX_RETRIES, wait)
                    await asyncio.sleep(wait)

            except asyncio.TimeoutError as exc:
                last_exc = exc
                if attempt < config.LLM_MAX_RETRIES:
                    logger.warning("Groq request timed out — retry %d/%d", attempt + 1, config.LLM_MAX_RETRIES)

            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < config.LLM_MAX_RETRIES:
                    logger.warning("Groq unexpected error — retry %d/%d: %s", attempt + 1, config.LLM_MAX_RETRIES, exc)
                    await asyncio.sleep(1)

        raise LLMProviderError("groq", f"All retries exhausted: {last_exc}") from last_exc


def _parse_response(raw: str, context: DocumentationContext, model: str) -> GeneratedDocumentation:
    """Parse and validate raw JSON from Groq into a GeneratedDocumentation model."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMProviderError("groq", f"Response was not valid JSON: {exc}\nRaw: {raw[:300]}") from exc

    try:
        params = [
            GeneratedParameter(
                name=p.get("name", ""),
                description=p.get("description", ""),
                type_hint=p.get("type_hint"),
            )
            for p in data.get("parameters", [])
        ]
        return GeneratedDocumentation(
            symbol=data.get("symbol", context.qualified_name),
            summary=data.get("summary", ""),
            parameters=params,
            returns=data.get("returns"),
            raises=data.get("raises", []),
            docstring=data.get("docstring", ""),
            provider="groq",
            model=model,
            raw_response=raw,
        )
    except Exception as exc:  # noqa: BLE001
        raise LLMProviderError("groq", f"Failed to parse response into schema: {exc}") from exc
