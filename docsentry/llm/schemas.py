"""Pydantic schemas for Phase 2 LLM input/output and validation results.

These are separate from the Phase 1 AST models to keep the two layers
cleanly decoupled.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ── Context fed INTO the LLM ──────────────────────────────────────────────────

class DocumentationContext(BaseModel):
    """All deterministic facts assembled by the Context Builder.

    The LLM receives this — it is the *only* source of truth the LLM may use.
    """

    file: str = Field(description="Relative file path, e.g. 'calculator.py'")
    qualified_name: str = Field(description="Fully-qualified symbol name, e.g. 'MyClass.my_method'")
    symbol_type: str = Field(description="function | method | class | async_function | async_method")

    # Signatures
    old_signature: str = Field(default="", description="Before-change function signature string")
    new_signature: str = Field(default="", description="After-change function signature string")

    # Parameters
    parameter_declarations: dict[str, str] = Field(default_factory=dict)
    old_param_names: list[str] = Field(default_factory=list)
    new_param_names: list[str] = Field(default_factory=list)
    added_params: list[str] = Field(default_factory=list, description="Parameters added in this change")
    removed_params: list[str] = Field(default_factory=list, description="Parameters removed in this change")

    # Annotations & decorators
    return_annotation: str | None = Field(default=None)
    decorators: list[str] = Field(default_factory=list)

    validation_feedback: list[str] = Field(default_factory=list)

    # Documentation history
    old_docstring: str | None = Field(default=None)

    # Source code snippet (deterministic from AST)
    source_code: str = Field(default="", description="Relevant source code of the changed symbol")

    # Change metadata from Phase 1
    change_types: list[str] = Field(default_factory=list, description="e.g. ['parameter_changed', 'body_modified']")
    documentation_impact: str = Field(default="HIGH", description="NONE | LOW | MEDIUM | HIGH")


# ── Output FROM the LLM ───────────────────────────────────────────────────────

class GeneratedParameter(BaseModel):
    """Documentation for a single parameter."""

    name: str
    description: str
    type_hint: str | None = None


class GeneratedDocumentation(BaseModel):
    """Structured documentation produced by an LLM provider.

    The schema is intentionally strict — the LLM must conform to it.
    """

    symbol: str = Field(description="Qualified name of the documented symbol")
    summary: str = Field(description="One-sentence summary of what the symbol does")
    parameters: list[GeneratedParameter] = Field(default_factory=list)
    returns: str | None = Field(default=None, description="What the function returns")
    raises: list[str] = Field(default_factory=list, description="Exception types explicitly raised (only if visible in source)")
    docstring: str = Field(description="Complete formatted Python docstring body (without triple quotes)")

    # Metadata about the generation
    provider: str = Field(default="unknown", description="Provider name, e.g. 'mock' or 'groq'")
    model: str = Field(default="", description="Model identifier used for generation")
    raw_response: str | None = Field(default=None, exclude=True, description="Raw LLM response (not serialised)")


# ── Validation ────────────────────────────────────────────────────────────────

class ValidationRuleResult(BaseModel):
    """Result of a single deterministic validation rule."""

    rule_name: str
    passed: bool
    message: str


class ValidationResult(BaseModel):
    """Aggregate outcome of all deterministic validation checks."""

    is_valid: bool
    symbol: str
    checks: list[ValidationRuleResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list, description="Human-readable failure messages")
    warnings: list[str] = Field(default_factory=list, description="Non-fatal advisory messages")
