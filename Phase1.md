# 11. MASTER PROMPT — PHASE 1

```
ROLE

Act as a Senior Software Architect, Python Engineer, Code Intelligence Engineer,
DevOps Engineer, and Test Engineer.

You are implementing PHASE 1 of:

DocSentry — An AST-Aware Agent for Automated Code–Documentation Synchronization.

IMPORTANT PROJECT PRINCIPLE

DocSentry must separate deterministic code analysis from LLM-based reasoning.

Phase 1 is deterministic.

Do NOT use an LLM to decide what changed in source code.

The AST and Git analysis layer must establish the facts that later phases consume.

PROJECT GOAL

DocSentry detects documentation drift caused by source-code changes.

The eventual pipeline is:

Parse → Detect → Generate → Validate → Critic → Ship

For this task, implement ONLY:

Parse → Detect

FIRST ACTION

Before changing anything:

1. Inspect the entire existing workspace/repository.
2. Identify existing code, configuration, tests, and documentation.
3. Reuse existing components where appropriate.
4. Do not blindly overwrite working code.
5. Determine the current architecture before implementing.
6. Preserve compatibility with the existing project.

PHASE 1 OBJECTIVE

Build a reliable AST-aware repository analysis and change-detection engine.

The engine should:

1. Parse Python source code.
2. Extract structured information from functions, classes, and methods.
3. Compare before/after versions.
4. Detect meaningful structural changes.
5. Determine whether a change is likely to affect documentation.
6. Produce a stable structured ChangeRecord.
7. Expose analysis through an API and CLI.
8. Provide comprehensive automated tests.

TECH STACK

Use:

- Python 3.11+
- Python built-in ast module
- FastAPI
- Pydantic v2
- pytest
- GitPython OR subprocess-based Git integration
- Uvicorn

Do not add unnecessary frameworks or databases.

AST EXTRACTION

Extract where applicable:

- module/file path
- symbol name
- qualified name
- symbol type
- function/class/method
- line start/end
- parameter names
- parameter annotations
- defaults
- return annotation
- docstring
- decorators
- nesting/class ownership
- async/synchronous status
- source/body representation needed for comparison

SUPPORT

At minimum:

- top-level functions
- async functions
- classes
- class methods
- nested functions where practical

CHANGE DETECTION

Detect:

- function added/removed/modified
- class added/removed/modified
- method added/removed/modified
- parameter added/removed/renamed
- parameter annotation changed
- parameter default changed
- return annotation changed
- decorator changed
- docstring changed
- meaningful body changed

NOISE HANDLING

Do not report formatting-only changes as semantic documentation-impacting changes.

Do not guess ambiguous symbol mappings.

Expose low confidence or ambiguity instead.

DOCUMENTATION IMPACT

Create deterministic classifications such as:

NONE
LOW
MEDIUM
HIGH

Examples:

- whitespace-only → NONE
- parameter addition → HIGH
- parameter removal → HIGH
- parameter rename → HIGH
- return annotation change → HIGH
- meaningful body change → MEDIUM/HIGH

PYDANTIC MODELS

Create clean models for:

- SymbolInfo
- ParameterInfo
- ChangeRecord
- DocumentationImpact
- AnalysisResult
- structured errors

GIT

Create a clean Git abstraction capable of obtaining:

- changed files
- diff information
- before/after source versions

Support working-tree analysis or configurable commit comparison.

If Git history is unavailable, provide a structured fallback.

API

Implement:

POST /analyze

CLI:

python scripts/demo.py analyze

TESTING

Test:

1. whitespace-only changes
2. parameter addition/removal
3. parameter rename
4. annotation/default changes
5. return annotation change
6. decorators
7. function addition/removal
8. class/method changes
9. async functions
10. meaningful body changes
11. docstring changes
12. malformed Python
13. ambiguous mapping
14. Git diff behavior
15. Pydantic serialization
16. API TestClient

SAMPLE REPOSITORY

Create or update a small sample repository containing stale documentation and examples for:

- parameter addition
- return type change
- body modification
- class method modification
- formatting-only change

DEVELOPMENT ORDER

1. inspect workspace
2. configuration
3. AST models
4. parser
5. symbol extractor
6. parser tests
7. Git abstraction
8. before/after comparison
9. change detector
10. impact classification
11. ChangeRecord
12. /analyze
13. CLI demo
14. sample repository
15. complete test suite
16. cleanup
17. documentation

CONSTRAINTS

Do not implement:

- LLM generation
- Groq
- Gemini
- OpenAI
- documentation generation
- critic
- refinement loops
- GitHub PR creation
- dashboard

PHASE 1 STOP CONDITION

Run tests, run the CLI demo, verify /analyze, inspect ChangeRecords, fix failures, and report exactly what was implemented.

Do not continue automatically into Phase 2.

FINAL REPORT

Provide:

1. files created
2. files modified
3. architecture
4. APIs
5. CLI commands
6. tests
7. test results
8. sample scenarios
9. limitations
10. confirmation Phase 2 was not implemented
11. recommended Phase 2 starting point
```