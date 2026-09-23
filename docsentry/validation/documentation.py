"""Deterministic documentation validator.

The validator checks LLM output against Phase 1 structural facts WITHOUT using
an LLM. All rules are algorithmic.

Important note on what deterministic validation CAN and CANNOT do:
- CAN guarantee: no phantom parameters, required fields present, symbol matches.
- CANNOT guarantee: semantic accuracy of the generated prose.

Validation rules (in order):
1. NonEmptyCheck    — summary and docstring are non-empty strings.
2. SchemaCheck      — all required model fields are present and non-None.
3. SymbolCheck      — generated.symbol matches context.qualified_name.
4. ParamPresence    — every AST parameter appears in generated.parameters.
5. PhantomParam     — no parameter in generated.parameters is absent from AST.
6. ReturnConsist    — if AST has return annotation, generated.returns is non-empty.
"""
from __future__ import annotations

from docsentry.llm.schemas import (
    DocumentationContext,
    GeneratedDocumentation,
    ValidationResult,
    ValidationRuleResult,
)


def _rule(name: str, passed: bool, message: str) -> ValidationRuleResult:
    return ValidationRuleResult(rule_name=name, passed=passed, message=message)


class DocumentationValidator:
    """Runs all deterministic validation rules against a GeneratedDocumentation."""

    def validate(
        self,
        generated: GeneratedDocumentation,
        context: DocumentationContext,
    ) -> ValidationResult:
        """Run all checks and return an aggregated ValidationResult.

        Args:
            generated: The documentation produced by an LLM provider.
            context: The DocumentationContext used to drive generation.

        Returns:
            ValidationResult with is_valid=True only if ALL checks pass.
        """
        checks: list[ValidationRuleResult] = [
            self._check_non_empty(generated),
            self._check_schema(generated),
            self._check_symbol(generated, context),
            self._check_param_presence(generated, context),
            self._check_phantom_params(generated, context),
            self._check_return_consistency(generated, context),
        ]

        errors = [c.message for c in checks if not c.passed]
        is_valid = all(c.passed for c in checks)

        return ValidationResult(
            is_valid=is_valid,
            symbol=context.qualified_name,
            checks=checks,
            errors=errors,
            warnings=[],
        )

    # ── Individual rules ───────────────────────────────────────────────────────

    @staticmethod
    def _check_non_empty(gen: GeneratedDocumentation) -> ValidationRuleResult:
        if not gen.summary or not gen.summary.strip():
            return _rule("NonEmptyCheck", False, "summary is empty")
        if not gen.docstring or not gen.docstring.strip():
            return _rule("NonEmptyCheck", False, "docstring is empty")
        return _rule("NonEmptyCheck", True, "summary and docstring are non-empty")

    @staticmethod
    def _check_schema(gen: GeneratedDocumentation) -> ValidationRuleResult:
        missing: list[str] = []
        if not gen.symbol:
            missing.append("symbol")
        if gen.summary is None:
            missing.append("summary")
        if gen.docstring is None:
            missing.append("docstring")
        if gen.parameters is None:
            missing.append("parameters")
        if missing:
            return _rule("SchemaCheck", False, f"Missing required fields: {', '.join(missing)}")
        return _rule("SchemaCheck", True, "All required schema fields are present")

    @staticmethod
    def _check_symbol(gen: GeneratedDocumentation, ctx: DocumentationContext) -> ValidationRuleResult:
        if gen.symbol != ctx.qualified_name:
            return _rule(
                "SymbolCheck",
                False,
                f"Symbol mismatch: generated for '{gen.symbol}' but expected '{ctx.qualified_name}'",
            )
        return _rule("SymbolCheck", True, f"Symbol '{gen.symbol}' matches context")

    @staticmethod
    def _check_param_presence(gen: GeneratedDocumentation, ctx: DocumentationContext) -> ValidationRuleResult:
        """Every AST parameter (excluding self/cls) must appear in generated docs."""
        ast_params = {n for n in ctx.new_param_names if n not in ("self", "cls")}
        doc_params = {p.name for p in gen.parameters}
        missing = ast_params - doc_params
        if missing:
            return _rule(
                "ParamPresenceCheck",
                False,
                f"Parameters present in AST but missing from documentation: {', '.join(sorted(missing))}",
            )
        return _rule("ParamPresenceCheck", True, "All AST parameters are documented")

    @staticmethod
    def _check_phantom_params(gen: GeneratedDocumentation, ctx: DocumentationContext) -> ValidationRuleResult:
        """No documented parameter may be absent from the AST."""
        ast_params = set(ctx.new_param_names)
        phantom = [p.name for p in gen.parameters if p.name not in ast_params]
        if phantom:
            return _rule(
                "PhantomParamCheck",
                False,
                f"Parameters documented but NOT in AST (hallucinated): {', '.join(phantom)}",
            )
        return _rule("PhantomParamCheck", True, "No phantom parameters detected")

    @staticmethod
    def _check_return_consistency(gen: GeneratedDocumentation, ctx: DocumentationContext) -> ValidationRuleResult:
        """If AST has a return annotation, the documentation must describe it."""
        if ctx.return_annotation and ctx.return_annotation != "None":
            if not gen.returns or not gen.returns.strip():
                return _rule(
                    "ReturnConsistencyCheck",
                    False,
                    f"Return annotation '{ctx.return_annotation}' exists in AST but 'returns' is empty in documentation",
                )
        return _rule("ReturnConsistencyCheck", True, "Return documentation is consistent with AST")
