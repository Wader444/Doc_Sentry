"""FastAPI request/response schemas for DocSentry.

Phase 1 schemas: AnalyzeRequest, AnalyzeResponse
Phase 2 schemas: GenerateDocsRequest, GenerateDocsResponse,
                 AnalyzeAndGenerateRequest, AnalyzeAndGenerateResponse
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from docsentry.ast_engine.models import ChangeRecord
from docsentry.llm.schemas import GeneratedDocumentation, ValidationResult


# ── Phase 1 ───────────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    repo_path: str = Field(..., description="Repository path to analyze")


class AnalyzeResponse(BaseModel):
    repository: str
    results: list[ChangeRecord]
    summary: dict[str, int] | None = None


# ── Phase 2 ───────────────────────────────────────────────────────────────────

class GenerateDocsRequest(BaseModel):
    """Request body for POST /generate-docs."""

    change_record: ChangeRecord = Field(..., description="Phase 1 ChangeRecord for the symbol to document")
    before_source: str | None = Field(default=None, description="Source code before the change (optional)")
    after_source: str | None = Field(default=None, description="Source code after the change")
    provider_name: str | None = Field(default=None, description="LLM provider override: 'mock' or 'groq'")


class GenerateDocsResponse(BaseModel):
    """Response from POST /generate-docs."""

    change_record: ChangeRecord
    generated: GeneratedDocumentation | None = None
    validation: ValidationResult | None = None
    error: str | None = None


class GenerationResult(BaseModel):
    """Single result entry in AnalyzeAndGenerateResponse."""

    change_record: ChangeRecord
    generated: GeneratedDocumentation | None = None
    validation: ValidationResult | None = None
    error: str | None = None


class AnalyzeAndGenerateRequest(BaseModel):
    """Request body for POST /analyze-and-generate."""

    before_files: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of file path → source code BEFORE the change",
    )
    after_files: dict[str, str] = Field(
        ...,
        description="Mapping of file path → source code AFTER the change",
    )
    provider_name: str | None = Field(default=None, description="LLM provider override: 'mock' or 'groq'")
    impact_filter: list[str] | None = Field(
        default=None,
        description="Only generate docs for changes with these impact levels (default: HIGH, MEDIUM)",
    )


class AnalyzeAndGenerateResponse(BaseModel):
    """Response from POST /analyze-and-generate."""

    total_changes: int
    generated_count: int
    skipped_count: int
    results: list[GenerationResult]
