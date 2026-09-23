"""Phase 2 test suite — all tests pass with MockProvider (no API key required).

Tests:
 1. test_mock_provider_generates_valid_output
 2. test_provider_interface_enforced
 3. test_context_builder_extracts_signatures
 4. test_context_builder_identifies_added_param
 5. test_context_builder_identifies_removed_param
 6. test_structured_output_parsed_correctly
 7. test_validator_passes_correct_output
 8. test_validator_catches_missing_parameter
 9. test_validator_catches_phantom_parameter
10. test_validator_catches_missing_return
11. test_validator_catches_empty_summary
12. test_validator_symbol_mismatch
13. test_generate_docs_api_endpoint
14. test_analyze_and_generate_api_endpoint
15. test_end_to_end_mock_pipeline
"""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from docsentry.app.main import app
from docsentry.ast_engine.models import ChangeRecord, DocumentationImpact, SymbolType
from docsentry.ast_engine.parser import PythonASTParser
from docsentry.generation.context_builder import build_context
from docsentry.generation.generator import generate_for_change
from docsentry.llm.base import LLMProvider, LLMProviderError
from docsentry.llm.mock_provider import MockProvider
from docsentry.llm.provider_factory import get_provider
from docsentry.llm.schemas import (
    DocumentationContext,
    GeneratedDocumentation,
    GeneratedParameter,
    ValidationResult,
)
from docsentry.validation.documentation import DocumentationValidator


# ── Fixtures ──────────────────────────────────────────────────────────────────

BEFORE_SOURCE = """\
def calculate_total(price, quantity):
    \"\"\"Calculate the total price.\"\"\"
    return price * quantity
"""

AFTER_SOURCE = """\
def calculate_total(price, quantity, tax=0.0) -> float:
    \"\"\"Calculate the total price including tax.\"\"\"
    return price * quantity * (1 + tax)
"""


def _parse(source: str, fname: str = "calc.py") -> dict:
    symbols = PythonASTParser(source, fname).extract_symbols()
    return {s.qualified_name: s for s in symbols}


def _make_change_record(**overrides) -> ChangeRecord:
    defaults = dict(
        file="calc.py",
        symbol_name="calculate_total",
        qualified_name="calculate_total",
        change_type="modified",
        changes=["parameter_changed", "return_annotation_changed"],
        documentation_impact=DocumentationImpact.HIGH,
        confidence=0.95,
    )
    defaults.update(overrides)
    return ChangeRecord(**defaults)


def _make_context(**overrides) -> DocumentationContext:
    defaults = dict(
        file="calc.py",
        qualified_name="calculate_total",
        symbol_type="function",
        old_signature="def calculate_total(price, quantity)",
        new_signature="def calculate_total(price, quantity, tax=0.0) -> float",
        old_param_names=["price", "quantity"],
        new_param_names=["price", "quantity", "tax"],
        added_params=["tax"],
        removed_params=[],
        return_annotation="float",
        decorators=[],
        old_docstring="Calculate the total price.",
        source_code=AFTER_SOURCE,
        change_types=["parameter_changed", "return_annotation_changed"],
        documentation_impact="HIGH",
    )
    defaults.update(overrides)
    return DocumentationContext(**defaults)


# ── Test 1: MockProvider generates valid output ────────────────────────────────

def test_mock_provider_generates_valid_output():
    provider = MockProvider()
    context = _make_context()
    result = asyncio.run(provider.generate(context))

    assert isinstance(result, GeneratedDocumentation)
    assert result.symbol == "calculate_total"
    assert result.summary and len(result.summary) > 0
    assert result.docstring and len(result.docstring) > 0
    assert result.provider == "mock"
    # Must document exactly the AST params (excluding none since no self/cls)
    doc_names = {p.name for p in result.parameters}
    assert doc_names == {"price", "quantity", "tax"}
    # Must document return since annotation is 'float'
    assert result.returns is not None and "float" in result.returns


# ── Test 2: Provider interface is abstract ────────────────────────────────────

def test_provider_interface_enforced():
    with pytest.raises(TypeError):
        LLMProvider()  # type: ignore[abstract]


# ── Test 3: Context Builder extracts signatures ───────────────────────────────

def test_context_builder_extracts_signatures():
    before_syms = _parse(BEFORE_SOURCE)
    after_syms = _parse(AFTER_SOURCE)
    record = _make_change_record()
    ctx = build_context(record, before_syms, after_syms)

    assert ctx.qualified_name == "calculate_total"
    assert "price" in ctx.old_signature
    assert "tax" in ctx.new_signature
    assert ctx.return_annotation == "float"
    assert ctx.old_docstring == "Calculate the total price."


# ── Test 4: Context Builder identifies added parameter ────────────────────────

def test_context_builder_identifies_added_param():
    before_syms = _parse(BEFORE_SOURCE)
    after_syms = _parse(AFTER_SOURCE)
    record = _make_change_record()
    ctx = build_context(record, before_syms, after_syms)

    assert "tax" in ctx.added_params
    assert "price" not in ctx.added_params
    assert "quantity" not in ctx.added_params


# ── Test 5: Context Builder identifies removed parameter ─────────────────────

def test_context_builder_identifies_removed_param():
    before_source = "def greet(name, title):\n    return f'{title} {name}'\n"
    after_source = "def greet(name):\n    return name\n"
    before_syms = _parse(before_source)
    after_syms = _parse(after_source)
    record = ChangeRecord(
        file="calc.py",
        symbol_name="greet",
        qualified_name="greet",
        change_type="modified",
        changes=["parameter_changed"],
        documentation_impact=DocumentationImpact.HIGH,
        confidence=0.95,
    )
    ctx = build_context(record, before_syms, after_syms)

    assert "title" in ctx.removed_params
    assert "name" not in ctx.removed_params


# ── Test 6: Structured output schema is valid ─────────────────────────────────

def test_structured_output_parsed_correctly():
    provider = MockProvider()
    context = _make_context()
    result = asyncio.run(provider.generate(context))

    # Pydantic model fields exist and have correct types
    assert isinstance(result.parameters, list)
    for p in result.parameters:
        assert isinstance(p, GeneratedParameter)
        assert isinstance(p.name, str)
        assert isinstance(p.description, str)
    assert isinstance(result.raises, list)


# ── Test 7: Validator passes correct output ───────────────────────────────────

def test_validator_passes_correct_output():
    provider = MockProvider()
    context = _make_context()
    generated = asyncio.run(provider.generate(context))
    validator = DocumentationValidator()
    result = validator.validate(generated, context)

    assert isinstance(result, ValidationResult)
    assert result.is_valid, f"Unexpected failures: {result.errors}"
    assert result.symbol == "calculate_total"


# ── Test 8: Validator catches missing parameter ───────────────────────────────

def test_validator_catches_missing_parameter():
    context = _make_context()
    # Generate docs that omit 'tax'
    generated = GeneratedDocumentation(
        symbol="calculate_total",
        summary="Calculates the total.",
        parameters=[
            GeneratedParameter(name="price", description="The price."),
            GeneratedParameter(name="quantity", description="The quantity."),
            # 'tax' deliberately omitted
        ],
        returns="The total as a float.",
        docstring="Calculates the total.",
        provider="test",
    )
    result = DocumentationValidator().validate(generated, context)

    assert not result.is_valid
    assert any("tax" in e for e in result.errors)
    assert any(c.rule_name == "ParamPresenceCheck" and not c.passed for c in result.checks)


# ── Test 9: Validator catches phantom parameter ───────────────────────────────

def test_validator_catches_phantom_parameter():
    context = _make_context()
    generated = GeneratedDocumentation(
        symbol="calculate_total",
        summary="Calculates the total.",
        parameters=[
            GeneratedParameter(name="price", description="The price."),
            GeneratedParameter(name="quantity", description="The quantity."),
            GeneratedParameter(name="tax", description="The tax."),
            GeneratedParameter(name="discount", description="INVENTED."),  # phantom!
        ],
        returns="The total as a float.",
        docstring="Calculates the total.",
        provider="test",
    )
    result = DocumentationValidator().validate(generated, context)

    assert not result.is_valid
    assert any("discount" in e for e in result.errors)
    assert any(c.rule_name == "PhantomParamCheck" and not c.passed for c in result.checks)


# ── Test 10: Validator catches missing return when annotation exists ───────────

def test_validator_catches_missing_return():
    context = _make_context(return_annotation="float")
    generated = GeneratedDocumentation(
        symbol="calculate_total",
        summary="Calculates the total.",
        parameters=[
            GeneratedParameter(name="price", description="The price."),
            GeneratedParameter(name="quantity", description="The quantity."),
            GeneratedParameter(name="tax", description="The tax."),
        ],
        returns=None,  # missing!
        docstring="Calculates the total.",
        provider="test",
    )
    result = DocumentationValidator().validate(generated, context)

    assert not result.is_valid
    assert any(c.rule_name == "ReturnConsistencyCheck" and not c.passed for c in result.checks)


# ── Test 11: Validator catches empty summary ──────────────────────────────────

def test_validator_catches_empty_summary():
    context = _make_context()
    generated = GeneratedDocumentation(
        symbol="calculate_total",
        summary="",  # empty!
        parameters=[
            GeneratedParameter(name="price", description="The price."),
            GeneratedParameter(name="quantity", description="The quantity."),
            GeneratedParameter(name="tax", description="The tax."),
        ],
        returns="float",
        docstring="Some docstring.",
        provider="test",
    )
    result = DocumentationValidator().validate(generated, context)

    assert not result.is_valid
    assert any(c.rule_name == "NonEmptyCheck" and not c.passed for c in result.checks)


# ── Test 12: Validator catches symbol mismatch ────────────────────────────────

def test_validator_symbol_mismatch():
    context = _make_context(qualified_name="calculate_total")
    generated = GeneratedDocumentation(
        symbol="wrong_function_name",  # mismatch!
        summary="Does something.",
        parameters=[
            GeneratedParameter(name="price", description="The price."),
            GeneratedParameter(name="quantity", description="The quantity."),
            GeneratedParameter(name="tax", description="The tax."),
        ],
        returns="float",
        docstring="Does something.",
        provider="test",
    )
    result = DocumentationValidator().validate(generated, context)

    assert not result.is_valid
    assert any(c.rule_name == "SymbolCheck" and not c.passed for c in result.checks)


# ── Test 13: /generate-docs API endpoint ──────────────────────────────────────

def test_generate_docs_api_endpoint():
    client = TestClient(app)
    payload = {
        "change_record": {
            "file": "calc.py",
            "symbol_name": "calculate_total",
            "qualified_name": "calculate_total",
            "change_type": "modified",
            "changes": ["parameter_changed", "return_annotation_changed"],
            "documentation_impact": "HIGH",
            "confidence": 0.95,
            "details": {},
        },
        "before_source": BEFORE_SOURCE,
        "after_source": AFTER_SOURCE,
        "provider_name": "mock",
    }
    response = client.post("/generate-docs", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()

    assert "generated" in data
    assert "validation" in data
    assert data["error"] is None
    assert data["generated"]["symbol"] == "calculate_total"
    assert data["validation"]["is_valid"] is True


# ── Test 14: /analyze-and-generate API endpoint ───────────────────────────────

def test_analyze_and_generate_api_endpoint():
    client = TestClient(app)
    payload = {
        "before_files": {"calc.py": BEFORE_SOURCE},
        "after_files": {"calc.py": AFTER_SOURCE},
        "provider_name": "mock",
    }
    response = client.post("/analyze-and-generate", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()

    assert "results" in data
    assert data["total_changes"] >= 1
    assert data["generated_count"] >= 1
    assert isinstance(data["results"], list)

    first = data["results"][0]
    assert "generated" in first
    assert "validation" in first


# ── Test 15: End-to-end MockProvider pipeline ─────────────────────────────────

def test_end_to_end_mock_pipeline():
    """Complete pipeline: changed code → ChangeRecord → Context → Docs → Validation."""
    from docsentry.change_engine.detector import analyze_repository

    before_files = {"calc.py": BEFORE_SOURCE}
    after_files = {"calc.py": AFTER_SOURCE}

    # Phase 1
    change_records = analyze_repository(before_files, after_files)
    assert len(change_records) >= 1
    affected = [r for r in change_records if r.documentation_impact == DocumentationImpact.HIGH]
    assert len(affected) >= 1

    record = affected[0]

    # Phase 2
    provider = MockProvider()
    generated, validation = asyncio.run(
        generate_for_change(
            change_record=record,
            before_source=BEFORE_SOURCE,
            after_source=AFTER_SOURCE,
            provider=provider,
        )
    )

    # Verify full pipeline outputs
    assert isinstance(generated, GeneratedDocumentation)
    assert isinstance(validation, ValidationResult)
    assert generated.provider == "mock"
    assert validation.is_valid, f"Pipeline produced invalid docs: {validation.errors}"
    assert "tax" in {p.name for p in generated.parameters}
    assert generated.returns is not None
