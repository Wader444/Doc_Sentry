# DocSentry_Master_Implementation_Guide (1)

# DocSentry — AST-Aware Agent for Automated Code–Documentation Synchronization

## 1. Project Overview

**DocSentry** is a lightweight developer tool designed to detect and reduce **documentation drift**: the situation where source code changes but its documentation—such as docstrings, README sections, or API descriptions—remains outdated.

The central idea is:

> **Do not ask an LLM to guess what changed. First determine the change structurally using AST analysis, then use the LLM for documentation generation and semantic validation.**
> 

The proposed end-to-end pipeline is:

**Parse → Detect → Generate → Validate → Ship**

The project proposal describes DocSentry as a three-person, three-month project using Python AST parsing, an LLM API, GitHub API/Actions, FastAPI, and a simple dashboard. The complete target system does not require model training, a vector database, or heavy RAG infrastructure.

The three implementation phases are:

1. **Phase 1 — AST Analysis & Change Detection**
2. **Phase 2 — LLM Documentation Generation & Deterministic Validation**
3. **Phase 3 — Critic/Refinement + GitHub PR Automation + Dashboard**

---

## 2. The Problem

Software repositories change continuously:

- function parameters are added or removed;
- arguments are renamed;
- return types change;
- functions/classes are refactored;
- decorators change;
- behavior changes;
- new functions and methods are introduced.

Documentation often does not change at the same time.

For example, a function may gain a new `tax` parameter while its existing docstring remains unchanged. The code is then correct, but its documentation is stale.

A naive solution would simply send a code diff to an LLM and ask it to update the documentation. The project proposal identifies the problem with this approach: without structural awareness, LLMs can generate plausible but incorrect documentation.

DocSentry therefore grounds the generation process in AST-derived information.

---

# 3. Core Research/Engineering Idea

DocSentry separates the system into deterministic and probabilistic responsibilities.

### Deterministic layer

The code-analysis layer answers:

- What symbols exist?
- Which function/class/method changed?
- What parameters changed?
- Did the return annotation change?
- Did decorators change?
- Did the body change?
- Was only formatting changed?
- Which documentation is likely affected?

This layer should **not use an LLM**.

### LLM layer

The LLM answers:

- How should the changed documentation be written?
- How can the documentation be expressed clearly?
- Does the generated documentation accurately describe the supplied code?

### Validation layer

The validation layer checks that generated documentation remains consistent with deterministic facts extracted from the code.

This separation is one of the most important architectural principles of DocSentry.

---

# 4. Target Architecture

```
                    ┌─────────────────────┐
                    │     Git Repository   │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │    Git Diff Engine   │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │      AST Engine      │
                    │ Parse + Extract      │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  Change Detection    │
                    │ + Impact Analysis    │
                    └──────────┬──────────┘
                               │
                         ChangeRecord
                               │
                               ▼
                    ┌─────────────────────┐
                    │   Context Builder    │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │    LLM Generator     │
                    │ Groq / other API     │
                    └──────────┬──────────┘
                               │
                     GeneratedDocumentation
                               │
                               ▼
                    ┌─────────────────────┐
                    │     Validator        │
                    │ deterministic checks │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ Critic / Refinement  │
                    │     Phase 3          │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ GitHub PR + Dashboard│
                    │     Phase 3          │
                    └─────────────────────┘
```

---

# 5. What We Are Building at Each Phase

## Phase 1 — AST Analysis & Change Detection

### Objective

Build the deterministic foundation of DocSentry.

At the end of Phase 1, the system should inspect a repository, parse Python source files, compare code versions, identify meaningful structural changes, and produce a machine-readable `ChangeRecord`.

### Pipeline

```
Repository
    ↓
Git Diff
    ↓
Python AST Parser
    ↓
Symbol Extraction
    ↓
Before/After Comparison
    ↓
Change Detection
    ↓
Documentation Impact
    ↓
ChangeRecord
```

### AST information to extract

For functions, classes, and methods:

- name;
- qualified name;
- module/file;
- line range;
- parameters;
- parameter annotations;
- default values;
- return annotation;
- docstring;
- decorators;
- nesting;
- async/synchronous status;
- relevant source/body representation.

### Changes to detect

At minimum:

- function added;
- function removed;
- function modified;
- class added/removed/modified;
- method changes;
- parameter added;
- parameter removed;
- parameter renamed;
- parameter annotation changed;
- parameter default changed;
- return annotation changed;
- decorator changed;
- docstring changed;
- meaningful function-body change.

### Changes to ignore or classify carefully

Whitespace-only and formatting-only changes should not normally be treated as documentation-impacting semantic changes.

Ambiguous symbol mappings should not be guessed.

The system should be able to return a low-confidence result when mapping cannot be established safely.

### Output

A structured model such as:

```json
{
  "file": "calculator.py",
  "symbol": "calculate_total",
  "change_type": "modified",
  "changes": [
    "parameter_added",
    "body_modified"
  ],
  "documentation_impact": "high",
  "confidence": 0.98
}
```

### API

```
POST /analyze
```

### CLI

```bash
python scripts/demo.py analyze
```

### Phase 1 success condition

Before moving to Phase 2:

- AST extraction works;
- Git changes can be mapped to symbols;
- semantic changes are detected;
- irrelevant formatting changes are ignored;
- malformed Python is handled gracefully;
- ambiguous mappings do not produce fabricated results;
- `ChangeRecord` output is stable.

---

# Phase 2 — LLM Documentation Generation & Validation

## Objective

Use the reliable Phase 1 `ChangeRecord` output as input to an LLM and generate updated documentation.

The LLM must receive **grounded context**, rather than being asked to inspect an uncontrolled repository and guess.

### Pipeline

```
Phase 1 ChangeRecord
        ↓
Context Builder
        ↓
Documentation Prompt
        ↓
LLM Provider
        ↓
Structured Documentation
        ↓
Deterministic Validator
        ↓
ValidationResult
```

### Context Builder

The context builder should assemble:

- file path;
- qualified symbol name;
- old signature;
- new signature;
- changed parameters;
- return annotation;
- decorators;
- relevant source code;
- existing documentation;
- detected change types;
- documentation impact.

### LLM abstraction

Use:

```
LLMProvider
   ├── MockProvider
   ├── GroqProvider
   └── Future providers
```

Groq can be the initial real provider, while MockProvider enables deterministic offline testing.

### Structured output

Conceptually:

```json
{
  "symbol": "calculate_total",
  "summary": "Calculates the total price including tax.",
  "parameters": [
    {
      "name": "price",
      "description": "Base price of the item."
    },
    {
      "name": "quantity",
      "description": "Number of items."
    },
    {
      "name": "tax",
      "description": "Tax rate applied to the subtotal."
    }
  ],
  "returns": "The final price including tax.",
  "docstring": "..."
}
```

### Critical generation rules

The LLM must:

1. Treat source code as authoritative.
2. Use Phase 1 structural facts.
3. Never invent parameters.
4. Never invent return values.
5. Never invent exceptions.
6. Never invent side effects.
7. Never invent business rules.
8. Avoid unsupported behavior claims.
9. Preserve documentation style where possible.
10. Return the required structured schema.

### Deterministic validation

Validate:

- parameter consistency;
- return consistency;
- symbol consistency;
- non-empty documentation;
- schema correctness.

### APIs

```
POST /generate-docs
POST /analyze-and-generate
```

### Phase 2 success condition

Demonstrate:

```
Changed Python code
       ↓
AST analysis
       ↓
ChangeRecord
       ↓
LLM generation
       ↓
GeneratedDocumentation
       ↓
ValidationResult
```

without depending on GitHub PR automation or the full autonomous critic loop.

---

# Phase 3 — Critic, Refinement, GitHub PR Automation & Dashboard

## Objective

Complete the end-to-end workflow described in the project proposal.

```
Parse
  ↓
Detect
  ↓
Generate
  ↓
Validate
  ↓
Critic
  ↓
Refine if required
  ↓
Approve
  ↓
Create GitHub PR
  ↓
Dashboard
```

### Critic

The critic receives:

- source code;
- AST facts;
- detected changes;
- generated documentation;
- validation results.

It evaluates whether the documentation accurately reflects the code.

### Refinement loop

```
Generate
   ↓
Validate
   ↓
Critic
   ↓
Pass? ── Yes → Approve
   │
   No
   ↓
Regenerate
   ↓
Validate
   ↓
Critic
```

Use a bounded maximum such as:

```
MAX_REFINEMENT_ATTEMPTS = 2
```

If attempts are exhausted, require human review.

### GitHub integration

After approval:

1. identify changed files;
2. apply documentation-only changes;
3. create a branch;
4. commit;
5. push;
6. open a Pull Request;
7. include analysis and validation information.

### Dashboard

Display:

- repository;
- analyzed commit/PR;
- changed symbols;
- documentation impact;
- generated documentation;
- validation status;
- critic status;
- refinement attempts;
- PR status.

---

# 6. Technology Stack

## Backend

- Python 3.11+
- FastAPI
- Pydantic v2
- Uvicorn

## Code Intelligence

- Python built-in `ast`
- GitPython or subprocess-based Git integration

## LLM

```
LLMProvider
├── MockProvider
└── GroqProvider
```

The provider must remain swappable.

## Testing

- pytest
- FastAPI TestClient

## Configuration

- `.env`
- environment variables
- configurable provider/model

## Version control / automation

- Git
- GitHub API
- GitHub Actions in the later phase

## Frontend

Keep the first dashboard lightweight. React should not become a Phase 1 dependency.

---

# 7. Suggested Project Structure

```
docsentry/
│
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── routes.py
│   │   └── schemas.py
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   └── exceptions.py
│   ├── ast_engine/
│   │   ├── parser.py
│   │   ├── models.py
│   │   └── extractor.py
│   ├── git_engine/
│   │   ├── diff.py
│   │   ├── repository.py
│   │   └── models.py
│   ├── change_engine/
│   │   ├── detector.py
│   │   └── models.py
│   ├── llm/
│   │   ├── base.py
│   │   ├── groq_provider.py
│   │   ├── mock_provider.py
│   │   ├── prompts.py
│   │   └── schemas.py
│   ├── generation/
│   │   ├── generator.py
│   │   └── models.py
│   ├── validation/
│   │   ├── syntax.py
│   │   └── documentation.py
│   └── critic/
│       ├── critic.py
│       └── models.py
│
├── tests/
├── sample_repo/
├── scripts/
│   └── demo.py
├── requirements.txt
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

The exact structure can be adapted after inspecting the existing workspace.

---

# 8. Development Philosophy

### Deterministic First

```
Code
 ↓
AST
 ↓
ChangeRecord
 ↓
LLM
```

not:

```
Code
 ↓
LLM guesses everything
```

### Modular

Each major responsibility should be independently testable.

### Provider-Agnostic

Application logic depends on `LLMProvider`, not directly on Groq.

### Fail Safely

If the system cannot confidently determine a change, report uncertainty instead of guessing.

### Small Changes

Generate documentation only for affected symbols instead of regenerating the whole repository.

### Human Review

The eventual GitHub PR remains reviewable. Automation supports developers rather than silently rewriting a repository.

---

# 9. Testing Strategy

## Phase 1

Test:

1. whitespace-only changes;
2. parameter addition;
3. parameter removal;
4. parameter rename;
5. return annotation change;
6. function removal;
7. class method change;
8. async function;
9. malformed Python;
10. missing docstring;
11. meaningful body change;
12. Git diff behavior;
13. API behavior.

Example:

```python
def add(a, b):
    return a + b
```

Changing only formatting should produce no meaningful documentation impact.

Adding `c` should produce a parameter-added change.

Changing `-> int` to `-> float` should produce a return-annotation change.

## Phase 2

Test:

- MockProvider;
- provider interface;
- context building;
- structured output parsing;
- parameter validation;
- return validation;
- symbol validation;
- empty documentation;
- malformed provider response;
- provider timeout/retry;
- `/generate-docs`;
- `/analyze-and-generate`;
- end-to-end MockProvider flow.

## Phase 3

Test:

- critic pass/fail;
- refinement;
- maximum refinement attempts;
- human-review status;
- dry-run;
- mocked GitHub operations;
- branch/commit/PR behavior;
- GitHub failure handling;
- complete orchestration;
- dashboard/status.

---

# 10. Phase Gates

## Gate 1 — Phase 1 Complete

Required:

- AST extraction works;
- change detection works;
- tests pass;
- `/analyze` works;
- CLI demo works;
- sample repository demonstrates meaningful changes;
- Phase 2 is not required.

Recommended commit:

```bash
git add .
git commit -m "feat: implement AST-aware change detection"
```

## Gate 2 — Phase 2 Complete

Required:

- `LLMProvider` works;
- `MockProvider` works;
- real provider works;
- structured generation works;
- deterministic validation works;
- generation endpoints work;
- tests pass.

Recommended commit:

```bash
git add .
git commit -m "feat: add documentation generation and validation"
```

## Gate 3 — Phase 3 Complete

Required:

- critic works;
- bounded refinement works;
- documentation changes can be applied safely;
- GitHub branch/commit/PR workflow works;
- dashboard shows synchronization status;
- end-to-end demonstration works.

---

# 11. Suggested Git Checkpoints

```
main
 │
 ├── project foundation
 ├── AST extraction
 ├── AST change detection
 ├── Phase 1 verified
 ├── LLM provider abstraction
 ├── documentation generation
 ├── deterministic validation
 ├── Phase 2 verified
 ├── critic
 ├── refinement
 ├── GitHub automation
 └── Phase 3 verified
```

Useful commits:

```bash
git commit -m "feat: add AST-aware symbol extraction"
git commit -m "feat: implement AST-aware change detection"
git commit -m "test: validate phase 1 change detection"
git commit -m "feat: add LLM provider abstraction"
git commit -m "feat: add documentation generation"
git commit -m "feat: add documentation validation"
git commit -m "feat: add critic-guided refinement"
git commit -m "feat: add GitHub PR synchronization"
git commit -m "feat: add synchronization dashboard"
```

---

# 12. Research Positioning

The supplied literature review covers:

- automated software documentation;
- LLM-based documentation generation;
- code-comment inconsistency detection and correction;
- repository-level documentation generation;
- documentation drift;
- change-impact analysis;
- AI-assisted software engineering.

The project proposal positions DocSentry around the combination of:

**AST-aware change detection + LLM documentation generation + critic-guided validation/refinement + CI/GitHub automation.**

The literature review also identifies future directions including scalability, incremental updates, IDE integration, traceability, multilingual support, and reducing hallucinations.

DocSentry should therefore preserve the distinction between:

```
Structural correctness
        +
Semantic generation
        +
Validation
        +
Automation
```

rather than treating documentation generation as a standalone text-generation problem.

---

# 13. Final Definition of Done

DocSentry is complete when a developer can make a meaningful source-code change and the system can:

1. identify the changed symbol;
2. identify the structural change;
3. determine documentation impact;
4. generate updated documentation using grounded context;
5. validate the generated documentation;
6. have a critic review it;
7. refine it within a bounded number of attempts;
8. require human review when confidence is insufficient;
9. optionally create a GitHub Pull Request containing the documentation change;
10. display synchronization state through the dashboard.

The central engineering rule is:

> **AST first. LLM second. Validation before automation.**
>