"""Generation Service — orchestrates the Phase 2 pipeline.

For each ChangeRecord:
    1. Parse before/after symbols for the affected file.
    2. Build DocumentationContext via ContextBuilder.
    3. Call provider.generate(context).
    4. Validate via DocumentationValidator.
    5. Return (GeneratedDocumentation, ValidationResult).

The service keeps provider code separate from pipeline logic.
"""
from __future__ import annotations

import asyncio
import logging

from docsentry.ast_engine.models import ChangeRecord, SymbolInfo
from docsentry.ast_engine.parser import PythonASTParser
from docsentry.generation.context_builder import build_context
from docsentry.llm.base import LLMProvider
from docsentry.llm.provider_factory import get_provider
from docsentry.llm.schemas import GeneratedDocumentation, ValidationResult
from docsentry.validation.documentation import DocumentationValidator

logger = logging.getLogger(__name__)

_validator = DocumentationValidator()


def _parse_symbol_map(file_name: str, source: str) -> dict[str, SymbolInfo]:
    """Parse source into a qualified_name → SymbolInfo mapping."""
    try:
        symbols = PythonASTParser(source, file_name).extract_symbols()
        return {s.qualified_name: s for s in symbols}
    except SyntaxError:
        return {}


async def generate_for_change(
    change_record: ChangeRecord,
    before_source: str | None,
    after_source: str | None,
    provider: LLMProvider | None = None,
) -> tuple[GeneratedDocumentation, ValidationResult]:
    """Run the full Phase 2 pipeline for a single ChangeRecord.

    Args:
        change_record: Phase 1 output for one changed symbol.
        before_source: Source code of the file before the change (may be None for new files).
        after_source: Source code of the file after the change (may be None for removed files).
        provider: LLM provider to use. Defaults to config-specified provider.

    Returns:
        Tuple of (GeneratedDocumentation, ValidationResult).
    """
    llm = provider or get_provider()

    before_symbols = _parse_symbol_map(change_record.file, before_source) if before_source else {}
    after_symbols = _parse_symbol_map(change_record.file, after_source) if after_source else {}

    context = build_context(change_record, before_symbols, after_symbols)
    generated = await llm.generate(context)
    validation = _validator.validate(generated, context)

    if not validation.is_valid:
        logger.warning(
            "Validation failed for %s: %s",
            change_record.qualified_name,
            "; ".join(validation.errors),
        )

    return generated, validation


async def generate_for_all_changes(
    change_records: list[ChangeRecord],
    before_files: dict[str, str],
    after_files: dict[str, str],
    provider: LLMProvider | None = None,
    impact_filter: set[str] | None = None,
) -> list[dict]:
    """Run Phase 2 pipeline for a list of ChangeRecords.

    Args:
        change_records: List of Phase 1 ChangeRecords.
        before_files: Mapping of file path → before source.
        after_files: Mapping of file path → after source.
        provider: LLM provider to use. Defaults to config.
        impact_filter: Only process records whose impact is in this set.
                       Defaults to {'HIGH', 'MEDIUM'}.

    Returns:
        List of result dicts, each containing 'change_record', 'generated', 'validation'.
    """
    if impact_filter is None:
        impact_filter = {"HIGH", "MEDIUM"}

    llm = provider or get_provider()
    results: list[dict] = []

    for record in change_records:
        if record.documentation_impact.value not in impact_filter:
            continue
        # Skip file-level pseudo-symbols
        if record.qualified_name in ("<file>",):
            continue

        before_src = before_files.get(record.file)
        after_src = after_files.get(record.file)

        try:
            generated, validation = await generate_for_change(record, before_src, after_src, llm)
            results.append({
                "change_record": record,
                "generated": generated,
                "validation": validation,
            })
        except Exception as exc:  # noqa: BLE001
            logger.error("Generation failed for %s: %s", record.qualified_name, exc)
            results.append({
                "change_record": record,
                "generated": None,
                "validation": None,
                "error": str(exc),
            })

    return results
