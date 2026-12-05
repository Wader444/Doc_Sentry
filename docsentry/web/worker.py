"""Isolated process for static parsing, draft generation, and structural checks."""
import asyncio
import json
import sys
import time
from docsentry.ast_engine.parser import PythonASTParser
from docsentry.change_engine.detector import compare_symbol
from docsentry.generation.context_builder import build_context
from docsentry.llm.provider_factory import get_provider
from docsentry.validation.documentation import DocumentationValidator


async def analyze(name, before, after, skipped, comparison, start):
    validator, provider = DocumentationValidator(), get_provider()
    rows, symbols, parsed, eligible = [], 0, 0, 0
    for path in sorted(before.keys() | after.keys()):
        try:
            def parse(source):
                return {s.qualified_name: s for s in PythonASTParser(source, path).extract_symbols()}
            old = parse(before.get(path, ""))
            new = parse(after.get(path, ""))
        except (SyntaxError, ValueError, RecursionError) as exc:
            skipped.append(f"{path} ({type(exc).__name__}, line {getattr(exc, 'lineno', '?')})")
            continue
        parsed += 1
        symbols += len(new)
        for key in sorted(old.keys() | new.keys()):
            change = compare_symbol(old.get(key), new.get(key))
            if not change:
                continue
            eligible += 1
            if len(rows) >= 300:
                continue
            ctx = build_context(change, old, new)
            item = new.get(key) or old[key]
            if not comparison:
                ctx.added_params = []
                ctx.old_docstring = item.docstring
                ctx.change_types = ["snapshot"]

            row = dict(file=path, symbol=key, line=item.line_start, signature=ctx.new_signature, previous=ctx.old_signature,
                       kind=item.symbol_type.value, changes=change.changes if comparison else ["documented" if item.docstring else "missing_docstring"],
                       status="Removed", draft="", checks=[], original=item.docstring or "")
            if key in new:
                row["status"] = "Pending"
                if provider.name == "mock" or len(rows) < 15:
                    try:
                        draft = await provider.generate(ctx)
                        validation = validator.validate(draft, ctx)
                        if not validation.is_valid and provider.name == "groq":
                            ctx.validation_feedback = validation.errors
                            draft = await provider.generate(ctx)
                            validation = validator.validate(draft, ctx)
                        row.update(status="Checked" if validation.is_valid else "Review", draft=draft.docstring,
                                   checks=[c.model_dump() for c in validation.checks])
                    except Exception:
                        row["status"] = "Provider error"
            rows.append(row)
    return dict(name=name, comparison=comparison, files=parsed, symbols=symbols, rows=rows, skipped=skipped,
                total=eligible, provider=provider.name, seconds=round(time.monotonic()-start, 2))


def main():
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (75, 80))
        resource.setrlimit(resource.RLIMIT_AS, (600 * 1024**2, 600 * 1024**2))
    payload = json.load(sys.stdin)
    json.dump(asyncio.run(analyze(*payload)), sys.stdout)


if __name__ == "__main__":
    main()
