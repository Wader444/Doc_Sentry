"""MockProvider — deterministic offline LLM provider.

Requires no API key.  Returns predictable, valid GeneratedDocumentation built
entirely from the DocumentationContext supplied by the Context Builder.

Design rules:
- Never invent parameters not present in context.new_param_names.
- Never invent return values beyond what context.return_annotation states.
- Always conform to GeneratedDocumentation schema.
- Produce consistent output for the same input (deterministic).
"""
from __future__ import annotations

from docsentry.llm.base import LLMProvider
from docsentry.llm.schemas import (
    DocumentationContext,
    GeneratedDocumentation,
    GeneratedParameter,
)


class MockProvider(LLMProvider):
    """Deterministic provider for testing and offline use."""

    @property
    def name(self) -> str:
        return "mock"

    async def generate(self, context: DocumentationContext) -> GeneratedDocumentation:
        """Generate documentation deterministically from context fields."""

        # Build parameter docs only from parameters that actually exist in AST
        params: list[GeneratedParameter] = []
        for pname in context.new_param_names:
            if pname in ("self", "cls"):
                continue  # skip implicit instance/class params
            added_marker = " (newly added)" if pname in context.added_params else ""
            params.append(
                GeneratedParameter(
                    name=pname,
                    description=context.parameter_declarations.get(pname, f"Parameter '{pname}'.") + added_marker,
                    type_hint=None,
                )
            )

        # Build a simple summary from available facts
        change_summary = _describe_changes(context)
        summary = (
            f"{context.qualified_name} — {change_summary}."
            if change_summary
            else f"Performs the operation defined in {context.qualified_name}."
        )

        if "snapshot" in context.change_types:
            prior = (context.old_docstring or "").strip().splitlines()
            summary = prior[0] if prior else f"{context.symbol_type.replace('_', ' ').capitalize()} declared as {context.new_signature}."

        # Build docstring body
        docstring_lines: list[str] = [summary, ""]

        if params:
            docstring_lines.append("Args:")
            for p in params:
                hint = f" ({p.type_hint})" if p.type_hint else ""
                docstring_lines.append(f"    {p.name}{hint}: {p.description}")
            docstring_lines.append("")

        returns_str: str | None = None
        if context.return_annotation:
            returns_str = f"Value of type {context.return_annotation}."
            docstring_lines.append("Returns:")
            docstring_lines.append(f"    {returns_str}")
            docstring_lines.append("")

        docstring = "\n".join(docstring_lines).rstrip()

        return GeneratedDocumentation(
            symbol=context.qualified_name,
            summary=summary,
            parameters=params,
            returns=returns_str,
            raises=[],
            docstring=docstring,
            provider=self.name,
            model="mock-deterministic-v1",
        )


def _describe_changes(context: DocumentationContext) -> str:
    """Produce a short natural-language description of the detected changes."""
    parts: list[str] = []
    if context.added_params:
        parts.append(f"added parameter(s): {', '.join(context.added_params)}")
    if context.removed_params:
        parts.append(f"removed parameter(s): {', '.join(context.removed_params)}")
    if "return_annotation_changed" in context.change_types:
        parts.append("return type changed")
    if "body_modified" in context.change_types and not parts:
        parts.append("implementation updated")
    return "; ".join(parts)
