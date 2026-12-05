"""Context Builder — assembles DocumentationContext from Phase 1 outputs.

The Context Builder is the bridge between the deterministic Phase 1 layer
(ChangeRecord, SymbolInfo) and the probabilistic LLM layer.

Responsibilities:
- Construct old/new signature strings from ParameterInfo lists.
- Identify added, removed, and retained parameters.
- Attach relevant source code snippet.
- Attach old docstring for style preservation.
- Never send the entire repository — only symbol-scoped information.
"""
from __future__ import annotations

from docsentry.ast_engine.models import ChangeRecord, SymbolInfo
from docsentry.llm.schemas import DocumentationContext


def _signature_string(symbol: SymbolInfo) -> str:
    """Build a human-readable signature string from a SymbolInfo."""
    if symbol.symbol_type.value == "class":
        return f"class {symbol.symbol_name}"
    parts: list[str] = []
    keyword_section = False
    for index, p in enumerate(symbol.parameters):
        token = p.name
        if p.kind == "KEYWORD_ONLY" and not keyword_section:
            parts.append("*")
            keyword_section = True
        if p.kind == "VAR_POSITIONAL":
            token = "*" + token
            keyword_section = True
        if p.kind == "VAR_KEYWORD":
            token = "**" + token
        if p.annotation:
            token += f": {p.annotation}"
        if p.default is not None:
            token += f" = {p.default}"
        parts.append(token)
        if p.kind == "POSITIONAL_ONLY" and (index + 1 == len(symbol.parameters) or symbol.parameters[index + 1].kind != "POSITIONAL_ONLY"):
            parts.append("/")
    sig = f"def {symbol.symbol_name}({', '.join(parts)})"
    if symbol.return_annotation:
        sig += f" -> {symbol.return_annotation}"
    return ("async " if symbol.is_async else "") + sig


def build_context(
    change_record: ChangeRecord,
    before_symbols: dict[str, SymbolInfo],
    after_symbols: dict[str, SymbolInfo],
) -> DocumentationContext:
    """Build a DocumentationContext from a ChangeRecord and symbol tables.

    Args:
        change_record: Phase 1 ChangeRecord for the changed symbol.
        before_symbols: Mapping of qualified_name → SymbolInfo before the change.
        after_symbols: Mapping of qualified_name → SymbolInfo after the change.

    Returns:
        DocumentationContext ready to be fed to an LLM provider.
    """
    qname = change_record.qualified_name
    before = before_symbols.get(qname)
    after = after_symbols.get(qname)

    # Determine the "current" symbol for signature and parameter extraction
    current = after or before

    old_sig = _signature_string(before) if before else ""
    new_sig = _signature_string(after) if after else ""

    old_param_names: list[str] = [p.name for p in before.parameters] if before else []
    new_param_names: list[str] = [p.name for p in after.parameters] if after else []

    added_params = [n for n in new_param_names if n not in old_param_names]
    removed_params = [n for n in old_param_names if n not in new_param_names]

    return DocumentationContext(
        file=change_record.file,
        qualified_name=qname,
        symbol_type=current.symbol_type.value if current else "function",
        old_signature=old_sig,
        new_signature=new_sig,
        parameter_declarations={p.name: (
            ("Declared type " + p.annotation + ". " if p.annotation else "") +
            ("Defaults to " + p.default + "." if p.default is not None else
             {"VAR_POSITIONAL": "Collects additional positional arguments.",
              "VAR_KEYWORD": "Collects additional keyword arguments.",
              "KEYWORD_ONLY": "Required keyword-only argument.",
              "POSITIONAL_ONLY": "Required positional-only argument."}.get(p.kind, "Required argument."))
        ) for p in after.parameters} if after else {},
        old_param_names=old_param_names,
        new_param_names=new_param_names,
        added_params=added_params,
        removed_params=removed_params,
        return_annotation=(after.return_annotation if after else (before.return_annotation if before else None)),
        decorators=(after.decorators if after else (before.decorators if before else [])),
        old_docstring=(before.docstring if before else None),
        source_code=(after.source if after else (before.source if before else "")),
        change_types=change_record.changes,
        documentation_impact=change_record.documentation_impact.value,
    )
