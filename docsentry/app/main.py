"""DocSentry FastAPI application.

Phase 1 routes (unchanged):
    GET  /health
    POST /analyze

Phase 2 routes (new):
    POST /generate-docs
    POST /analyze-and-generate
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from docsentry.app.schemas import (
    AnalyzeAndGenerateRequest,
    AnalyzeAndGenerateResponse,
    AnalyzeRequest,
    AnalyzeResponse,
    GenerateDocsRequest,
    GenerateDocsResponse,
    GenerationResult,
)
from docsentry.ast_engine.models import ChangeRecord, DocumentationImpact
from docsentry.change_engine.detector import analyze_repository
from docsentry.generation.generator import generate_for_all_changes, generate_for_change
from docsentry.llm.provider_factory import get_provider

logger = logging.getLogger(__name__)

app = FastAPI(
    title="DocSentry",
    description="AST-Aware Agent for Automated Code–Documentation Synchronization",
    version="2.0.0",
)


# ── Phase 1 ───────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "phase": "2"}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    repo_path = Path(request.repo_path)
    if not repo_path.exists():
        return JSONResponse(status_code=404, content={"detail": "Repository not found"})

    files: dict[str, str] = {}
    for path in sorted(repo_path.rglob("*.py")):
        if ".venv" in path.parts or "site-packages" in path.parts:
            continue
        try:
            files[str(path.relative_to(repo_path))] = path.read_text(encoding="utf-8")
        except Exception:
            continue

    results = analyze_repository(files, files)
    summary = {
        "total": len(results),
        "high": sum(1 for r in results if r.documentation_impact == DocumentationImpact.HIGH),
        "medium": sum(1 for r in results if r.documentation_impact == DocumentationImpact.MEDIUM),
        "low": sum(1 for r in results if r.documentation_impact == DocumentationImpact.LOW),
        "none": sum(1 for r in results if r.documentation_impact == DocumentationImpact.NONE),
    }
    return AnalyzeResponse(repository=str(repo_path), results=results, summary=summary)


# ── Phase 2 ───────────────────────────────────────────────────────────────────

@app.post("/generate-docs", response_model=GenerateDocsResponse)
async def generate_docs(request: GenerateDocsRequest):
    """Generate documentation for a single ChangeRecord supplied by the caller."""
    try:
        provider = get_provider(request.provider_name)
        generated, validation = await generate_for_change(
            change_record=request.change_record,
            before_source=request.before_source,
            after_source=request.after_source,
            provider=provider,
        )
        return GenerateDocsResponse(
            change_record=request.change_record,
            generated=generated,
            validation=validation,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Error in /generate-docs: %s", exc)
        return GenerateDocsResponse(
            change_record=request.change_record,
            error=str(exc),
        )


@app.post("/analyze-and-generate", response_model=AnalyzeAndGenerateResponse)
async def analyze_and_generate(request: AnalyzeAndGenerateRequest):
    """Run Phase 1 analysis on provided file contents, then generate documentation
    for all symbols with HIGH or MEDIUM documentation impact.
    """
    # Phase 1 — deterministic change detection
    change_records: list[ChangeRecord] = analyze_repository(
        request.before_files, request.after_files
    )

    impact_filter: set[str] = (
        set(request.impact_filter) if request.impact_filter else {"HIGH", "MEDIUM"}
    )

    provider = get_provider(request.provider_name)

    # Phase 2 — documentation generation + validation
    raw_results = await generate_for_all_changes(
        change_records=change_records,
        before_files=request.before_files,
        after_files=request.after_files,
        provider=provider,
        impact_filter=impact_filter,
    )

    results: list[GenerationResult] = [
        GenerationResult(
            change_record=r["change_record"],
            generated=r.get("generated"),
            validation=r.get("validation"),
            error=r.get("error"),
        )
        for r in raw_results
    ]

    return AnalyzeAndGenerateResponse(
        total_changes=len(change_records),
        generated_count=sum(1 for r in results if r.generated is not None),
        skipped_count=len(change_records) - len(results),
        results=results,
    )
