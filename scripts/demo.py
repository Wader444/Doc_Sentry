#!/usr/bin/env python3
"""DocSentry CLI — Phase 1 & Phase 2 demo runner.

Usage:
    python scripts/demo.py analyze [repo_path]
    python scripts/demo.py generate [repo_path] [--provider mock|groq]
    python scripts/demo.py analyze-and-generate [repo_path] [--provider mock|groq]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from docsentry.change_engine.detector import analyze_repository
from docsentry.generation.generator import generate_for_all_changes
from docsentry.llm.provider_factory import get_provider


def _collect_files(repo_path: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for file_path in sorted(repo_path.rglob("*.py")):
        if ".venv" in file_path.parts or "site-packages" in file_path.parts:
            continue
        try:
            files[str(file_path.relative_to(repo_path))] = file_path.read_text(encoding="utf-8")
        except Exception:
            continue
    return files


def _resolve_before_after(repo_path: Path) -> tuple[dict[str, str], dict[str, str]]:
    before_path = repo_path / "before"
    after_path = repo_path / "after"
    if before_path.exists() and after_path.exists():
        return _collect_files(before_path), _collect_files(after_path)
    files = _collect_files(repo_path)
    return files, files


def cmd_analyze(args) -> None:
    """Phase 1: detect structural changes."""
    repo_path = Path(args.repo_path)
    before_files, after_files = _resolve_before_after(repo_path)
    results = analyze_repository(before_files, after_files)
    print(json.dumps([item.model_dump(mode="json") for item in results], indent=2))


async def cmd_generate(args) -> None:
    """Phase 2: generate docs for changed symbols using MockProvider."""
    repo_path = Path(args.repo_path)
    before_files, after_files = _resolve_before_after(repo_path)

    provider = get_provider(args.provider)
    change_records = analyze_repository(before_files, after_files)

    results = await generate_for_all_changes(
        change_records=change_records,
        before_files=before_files,
        after_files=after_files,
        provider=provider,
    )

    for r in results:
        rec = r["change_record"]
        gen = r.get("generated")
        val = r.get("validation")
        err = r.get("error")

        print(f"\n{'=' * 60}")
        print(f"Symbol:  {rec.qualified_name}")
        print(f"File:    {rec.file}")
        print(f"Impact:  {rec.documentation_impact.value}")
        if err:
            print(f"ERROR:   {err}")
        else:
            print(f"\n--- Generated Documentation ---")
            print(f"Summary: {gen.summary}")
            print(f"Docstring:\n{gen.docstring}")
            print(f"\n--- Validation ---")
            print(f"Valid:   {val.is_valid}")
            for check in val.checks:
                status = "[PASS]" if check.passed else "[FAIL]"
                print(f"  {status} {check.rule_name}: {check.message}")


async def cmd_analyze_and_generate(args) -> None:
    """Phase 1 + Phase 2 combined pipeline."""
    repo_path = Path(args.repo_path)
    before_files, after_files = _resolve_before_after(repo_path)

    provider = get_provider(args.provider)
    change_records = analyze_repository(before_files, after_files)

    print(f"Phase 1: detected {len(change_records)} change record(s).")

    results = await generate_for_all_changes(
        change_records=change_records,
        before_files=before_files,
        after_files=after_files,
        provider=provider,
    )

    print(f"Phase 2: generated docs for {len(results)} symbol(s).\n")

    for r in results:
        rec = r["change_record"]
        gen = r.get("generated")
        val = r.get("validation")
        err = r.get("error")

        print(f"{'=' * 60}")
        print(f"Symbol:  {rec.qualified_name}  ({rec.change_type})")
        if err:
            print(f"ERROR:   {err}")
        elif gen and val:
            print(f"Summary: {gen.summary}")
            print(f"Valid:   {val.is_valid}  (errors: {val.errors or 'none'})")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="DocSentry CLI")
    sub = parser.add_subparsers(dest="action", required=True)

    # analyze (Phase 1)
    p1 = sub.add_parser("analyze", help="Phase 1: detect structural changes")
    p1.add_argument("repo_path", nargs="?", default=".", help="Repository path")

    # generate (Phase 2, MockProvider by default)
    p2 = sub.add_parser("generate", help="Phase 2: generate docs for changed symbols")
    p2.add_argument("repo_path", nargs="?", default=".", help="Repository path")
    p2.add_argument("--provider", default=None, help="LLM provider (mock|groq)")

    # analyze-and-generate (combined)
    p3 = sub.add_parser("analyze-and-generate", help="Full Phase 1 + Phase 2 pipeline")
    p3.add_argument("repo_path", nargs="?", default=".", help="Repository path")
    p3.add_argument("--provider", default=None, help="LLM provider (mock|groq)")

    args = parser.parse_args()

    if args.action == "analyze":
        cmd_analyze(args)
    elif args.action == "generate":
        asyncio.run(cmd_generate(args))
    elif args.action == "analyze-and-generate":
        asyncio.run(cmd_analyze_and_generate(args))


if __name__ == "__main__":
    main()
