from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from docsentry.ast_engine.models import ParameterInfo, SymbolInfo, SymbolType


class PythonASTParser:
    def __init__(self, source: str, file_path: str):
        self.source = source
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
        params = []
        for arg in self._iter_args(node.args):
            params.append(
                ParameterInfo(
                    name=arg.arg,
                    annotation=self._annotation_to_string(arg.annotation),
                    default=self._default_to_string(arg),
                    kind=self._kind_name(arg),
                )
            )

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

    def _iter_args(self, args: ast.arguments):
        positional = list(args.posonlyargs) + list(args.args)
        defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
        for arg, default in zip(positional, defaults):
            arg_obj = type("ArgWrapper", (), {"arg": arg.arg, "annotation": arg.annotation})()
            arg_obj.default = default
            yield arg_obj
        if args.vararg:
            yield type("ArgWrapper", (), {"arg": args.vararg.arg, "annotation": args.vararg.annotation, "default": None})()
        for arg, default in zip(args.kwonlyargs, args.kw_defaults):
            arg_obj = type("ArgWrapper", (), {"arg": arg.arg, "annotation": arg.annotation, "default": default})()
            yield arg_obj
        if args.kwarg:
            yield type("ArgWrapper", (), {"arg": args.kwarg.arg, "annotation": args.kwarg.annotation, "default": None})()

    def _annotation_to_string(self, annotation: ast.AST | None) -> str | None:
        if annotation is None:
            return None
        return ast.unparse(annotation)

    def _default_to_string(self, arg: Any) -> str | None:
        default = getattr(arg, "default", None)
        return ast.unparse(default) if default is not None else None

    def _kind_name(self, arg: Any) -> str:
        return "POSITIONAL_OR_KEYWORD"

    def _expr_to_string(self, expr: ast.AST) -> str:
        return ast.unparse(expr)

    def _get_docstring(self, node: ast.AST) -> str | None:
        doc = ast.get_docstring(node)
        return doc if doc is not None else None

    def _source_segment(self, node: ast.AST) -> str:
        if not hasattr(node, "lineno") or not hasattr(node, "end_lineno"):
            return ""
        lines = self.source.splitlines()
        start = max(0, node.lineno - 1)
        end = node.end_lineno if node.end_lineno is not None else node.lineno
        return "\n".join(lines[start:end])


def parse_python_file(file_path: str | Path) -> list[SymbolInfo]:
    path = Path(file_path)
    source = path.read_text(encoding="utf-8")
    parser = PythonASTParser(source, str(path))
    return parser.extract_symbols()
