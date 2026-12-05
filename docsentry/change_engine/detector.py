from __future__ import annotations

import ast

from docsentry.ast_engine.models import ChangeRecord, DocumentationImpact, SymbolInfo
from docsentry.ast_engine.parser import PythonASTParser


def _collapse_whitespace(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(value.split())


def _is_whitespace_only_change(before: str | None, after: str | None) -> bool:
    return before is not None and after is not None and before != after and _collapse_whitespace(before) == _collapse_whitespace(after)


def _symbol_map(symbols: list[SymbolInfo]) -> dict[str, SymbolInfo]:
    return {symbol.qualified_name: symbol for symbol in symbols}


def _parse_symbols(file_name: str, source: str) -> list[SymbolInfo]:
    try:
        return PythonASTParser(source, file_name).extract_symbols()
    except SyntaxError:
        return []


def analyze_repository(before_files: dict[str, str], after_files: dict[str, str]) -> list[ChangeRecord]:
    results: list[ChangeRecord] = []
    all_files = sorted(set(before_files) | set(after_files))

    for file_name in all_files:
        before_source = before_files.get(file_name)
        after_source = after_files.get(file_name)

        if before_source is None and after_source is None:
            continue

        if before_source is None or after_source is None:
            before_symbols = _parse_symbols(file_name, before_source or "") if before_source is not None else []
            after_symbols = _parse_symbols(file_name, after_source or "") if after_source is not None else []
            for symbol in before_symbols or after_symbols:
                if symbol.qualified_name:
                    results.append(
                        ChangeRecord(
                            file=file_name,
                            symbol_name=symbol.symbol_name,
                            qualified_name=symbol.qualified_name,
                            change_type="added" if after_source is not None else "removed",
                            changes=["symbol_added" if after_source is not None else "symbol_removed"],
                            documentation_impact=DocumentationImpact.HIGH,
                            confidence=0.95,
                        )
                    )
            continue

        if before_source == after_source:
            continue

        if _is_whitespace_only_change(before_source, after_source):
            results.append(
                ChangeRecord(
                    file=file_name,
                    symbol_name="<file>",
                    qualified_name="<file>",
                    change_type="modified",
                    changes=["formatting_only"],
                    documentation_impact=DocumentationImpact.NONE,
                    confidence=1.0,
                    details={"reason": "Formatting-only change"},
                )
            )
            continue

        before_symbols = _parse_symbols(file_name, before_source)
        after_symbols = _parse_symbols(file_name, after_source)
        symbol_names = sorted(set(_symbol_map(before_symbols)) | set(_symbol_map(after_symbols)))

        for qualified_name in symbol_names:
            before_symbol = _symbol_map(before_symbols).get(qualified_name)
            after_symbol = _symbol_map(after_symbols).get(qualified_name)
            record = compare_symbol(before_symbol, after_symbol)
            if record is not None:
                results.append(record)

        if not results or not any(record.file == file_name for record in results):
            results.append(
                ChangeRecord(
                    file=file_name,
                    symbol_name="<file>",
                    qualified_name="<file>",
                    change_type="modified",
                    changes=["body_modified"],
                    documentation_impact=DocumentationImpact.HIGH,
                    confidence=0.85,
                    details={"reason": "Repository file changed without a matched symbol"},
                )
            )

    return results


def compare_symbol(before: SymbolInfo | None, after: SymbolInfo | None) -> ChangeRecord | None:
    if before is None and after is None:
        return None
    if before is None:
        return ChangeRecord(
            file=after.file if after else "",
            symbol_name=after.symbol_name if after else "",
            qualified_name=after.qualified_name if after else "",
            change_type="added",
            changes=["symbol_added"],
            documentation_impact=DocumentationImpact.HIGH,
            confidence=0.95,
        )
    if after is None:
        return ChangeRecord(
            file=before.file,
            symbol_name=before.symbol_name,
            qualified_name=before.qualified_name,
            change_type="removed",
            changes=["symbol_removed"],
            documentation_impact=DocumentationImpact.HIGH,
            confidence=0.95,
        )

    changes: list[str] = []
    before_params = [p.model_dump() for p in before.parameters]
    after_params = [p.model_dump() for p in after.parameters]
    if before_params != after_params:
        changes.append("parameter_changed")
    if before.return_annotation != after.return_annotation:
        changes.append("return_annotation_changed")
    if before.docstring != after.docstring:
        changes.append("docstring_changed")
    if before.decorators != after.decorators:
        changes.append("decorator_changed")
    if before.source != after.source:
        changes.append("body_modified")

    if not changes:
        return None

    impact = DocumentationImpact.HIGH if any(c in {"parameter_changed", "return_annotation_changed", "docstring_changed"} for c in changes) else DocumentationImpact.MEDIUM
    return ChangeRecord(
        file=before.file,
        symbol_name=before.qualified_name,
        qualified_name=before.qualified_name,
        change_type="modified",
        changes=changes,
        documentation_impact=impact,
        confidence=0.9,
    )
