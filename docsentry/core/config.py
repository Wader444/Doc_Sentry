"""DocSentry core configuration.

Reads settings from environment variables or a .env file.
Provides safe defaults so the system works offline with MockProvider.
"""
from __future__ import annotations

import os
from pathlib import Path

# Load .env if present — never raise if file missing
try:
    from dotenv import load_dotenv

    _env_path = Path(__file__).resolve().parents[2] / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
except ImportError:
    # python-dotenv not installed yet — fall back to os.environ only
    pass


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def _get_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


# ── LLM Provider ──────────────────────────────────────────────────────────────
LLM_PROVIDER: str = _get("LLM_PROVIDER", "mock")

# ── Groq ──────────────────────────────────────────────────────────────────────
GROQ_API_KEY: str = _get("GROQ_API_KEY", "")
GROQ_MODEL: str = _get("GROQ_MODEL", "llama-3.3-70b-versatile")

# ── Request tuning ────────────────────────────────────────────────────────────
LLM_TIMEOUT: float = _get_float("LLM_TIMEOUT", 30.0)
LLM_MAX_RETRIES: int = _get_int("LLM_MAX_RETRIES", 2)
