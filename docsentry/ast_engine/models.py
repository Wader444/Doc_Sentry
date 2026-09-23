from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class DocumentationImpact(str, Enum):
    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class SymbolType(str, Enum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    ASYNC_FUNCTION = "async_function"
    ASYNC_METHOD = "async_method"


class ParameterInfo(BaseModel):
    name: str
    annotation: str | None = None
    default: str | None = None
    kind: str = "POSITIONAL_OR_KEYWORD"


class SymbolInfo(BaseModel):
    file: str
    symbol_name: str
    qualified_name: str
    symbol_type: SymbolType
    line_start: int
    line_end: int
    parameters: list[ParameterInfo] = Field(default_factory=list)
    return_annotation: str | None = None
    docstring: str | None = None
    decorators: list[str] = Field(default_factory=list)
    is_async: bool = False
    class_name: str | None = None
    source: str | None = None
    lineno: int | None = None


class ChangeRecord(BaseModel):
    file: str
    symbol_name: str
    qualified_name: str
    change_type: str
    changes: list[str]
    documentation_impact: DocumentationImpact
    confidence: float
    details: dict[str, Any] = Field(default_factory=dict)


class AnalysisResult(BaseModel):
    total_symbols: int
    changed_symbols: int
    results: list[ChangeRecord]


class AnalysisError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
