from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from docsentry.ast_engine.models import ParameterInfo, SymbolInfo, SymbolType


class PythonASTParser:
    def __init__(self, source: str, file_path: str):
        self.source = source
        self.lines = source.splitlines()
        self.file_path = file_path
        self.tree = ast.parse(source)

    def extract_symbols(self) -> list[SymbolInfo]:
        symbols: list[SymbolInfo] = []
        for node in self.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append(self._extract_function(node, parent_class=None))
            elif isinstance(node, ast.ClassDef):
                symbols.append(self._extract_class(node))
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        symbols.append(self._extract_function(item, parent_class=node.name))
        return symbols

    def _extract_class(self, node: ast.ClassDef) -> SymbolInfo:
        return SymbolInfo(
            file=self.file_path,
            symbol_name=node.name,
            qualified_name=node.name,
            symbol_type=SymbolType.CLASS,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            docstring=self._get_docstring(node),
            decorators=[self._expr_to_string(d) for d in node.decorator_list],
            source=self._source_segment(node),
        )

    def _extract_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, parent_class: str | None) -> SymbolInfo:
        params = list(self._parameters(node.args))

        qualified_name = f"{parent_class}.{node.name}" if parent_class else node.name
        symbol_type = SymbolType.ASYNC_METHOD if parent_class and isinstance(node, ast.AsyncFunctionDef) else (
            SymbolType.METHOD if parent_class else (
                SymbolType.ASYNC_FUNCTION if isinstance(node, ast.AsyncFunctionDef) else SymbolType.FUNCTION
            )
        )
        return SymbolInfo(
            file=self.file_path,
            symbol_name=node.name,
            qualified_name=qualified_name,
            symbol_type=symbol_type,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            parameters=params,
            return_annotation=self._annotation_to_string(node.returns),
            docstring=self._get_docstring(node),
            decorators=[self._expr_to_string(d) for d in node.decorator_list],
            is_async=isinstance(node, ast.AsyncFunctionDef),
            class_name=parent_class,
            source=self._source_segment(node),
        )

    def _parameters(self, args: ast.arguments):
        positional = args.posonlyargs + args.args
        defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
        def parameter(arg, default, kind):
            return ParameterInfo(name=arg.arg, annotation=self._annotation_to_string(arg.annotation),
                                 default=self._annotation_to_string(default), kind=kind)
        for index, (arg, default) in enumerate(zip(positional, defaults)):
            yield parameter(arg, default, "POSITIONAL_ONLY" if index < len(args.posonlyargs) else "POSITIONAL_OR_KEYWORD")
        if args.vararg:
            yield parameter(args.vararg, None, "VAR_POSITIONAL")
        for arg, default in zip(args.kwonlyargs, args.kw_defaults):
            yield parameter(arg, default, "KEYWORD_ONLY")
        if args.kwarg:
            yield parameter(args.kwarg, None, "VAR_KEYWORD")

    def _annotation_to_string(self, annotation: ast.AST | None) -> str | None:
        if annotation is None:
            return None
        return ast.unparse(annotation)

    def _expr_to_string(self, expr: ast.AST) -> str:
        return ast.unparse(expr)

    def _get_docstring(self, node: ast.AST) -> str | None:
        doc = ast.get_docstring(node)
        return doc if doc is not None else None

    def _source_segment(self, node: ast.AST) -> str:
        if not hasattr(node, "lineno") or not hasattr(node, "end_lineno"):
            return ""
        lines = self.lines
        start = max(0, node.lineno - 1)
        end = node.end_lineno if node.end_lineno is not None else node.lineno
        return "\n".join(lines[start:end])


def parse_python_file(file_path: str | Path) -> list[SymbolInfo]:
    path = Path(file_path)
    source = path.read_text(encoding="utf-8")
    parser = PythonASTParser(source, str(path))
    return parser.extract_symbols()
