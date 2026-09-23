# DocSentry — Project Status & Phase 2 Completion Report

**Project Title:** DocSentry — AST-Aware Agent for Automated Code–Documentation Synchronization  
**Current Milestone:** Phase 2 Complete (Phase 1 & Phase 2 Verified)  
**Date:** September 2026  
**Status:** Ready for Phase 3 Implementation  

---

## 1. Project Overview

### 1.1 The Core Problem: Documentation Drift
In active software development, source code evolves rapidly:
- Parameters are added, renamed, reordered, or removed.
- Return types and type annotations are updated.
- Function behaviors and exceptions change.
- Classes and methods are refactored or introduced.

However, developer documentation—especially docstrings, module documentation, and API specifications—often fails to update simultaneously. This creates **documentation drift**, where documentation claims one signature or behavior while the underlying code executes another. Stale documentation causes developer friction, integration bugs, and invalid automated API docs.

### 1.2 The DocSentry Thesis
Existing naive AI documentation tools take entire raw Git diffs or files and prompt an LLM: *"Here is a diff, write the documentation."* This approach suffers from hallucinations: LLMs frequently fabricate parameters that do not exist, misinterpret type annotations, omit changed arguments, or hallucinate side effects.

DocSentry solves this by enforcing an architectural principle:
> **"AST first. LLM second. Validation before automation."**  
> *Do not ask an LLM to guess what changed in code. First determine the change deterministically using Abstract Syntax Tree (AST) analysis, then ground the LLM with structured facts, and finally validate the output deterministically before shipping.*

### 1.3 The 6-Stage End-to-End Pipeline
```
┌─────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌────────┐     ┌──────┐
│  Parse  │ ──> │  Detect  │ ──> │ Generate │ ──> │ Validate │ ──> │ Critic │ ──> │ Ship │
└─────────┘     └──────────┘     └──────────┘     └──────────┘     └────────┘     └──────┘
  Phase 1         Phase 1          Phase 2          Phase 2          Phase 3        Phase 3
(AST Engine)   (Change Engine)  (LLM Provider)   (Rule Checks)   (Refinement)   (PR & UI)
```

---

## 2. What the Project Can Do Till Now (Phase 1 & Phase 2)

As of the completion of **Phase 2**, DocSentry features a fully operational, test-covered deterministic analysis engine, a modular LLM generation layer, and a deterministic validation engine.

### 2.1 Phase 1 Accomplishments: AST Analysis & Change Detection
Phase 1 established the deterministic foundation of DocSentry, operating entirely without LLMs:

1. **Python AST Parsing (`docsentry/ast_engine/`)**:
   - Built with Python's native `ast` module (zero heavy dependencies).
   - Extracts comprehensive metadata for modules, top-level functions, synchronous/asynchronous routines, classes, and methods.
   - Extracts parameter names, type annotations, default values, return annotations, decorators, docstrings, and line spans.
2. **Structural Change Detection (`docsentry/change_engine/`)**:
   - Performs granular symbol comparison between two repository states (`before` vs. `after`).
   - Identifies structural changes:
     - Function / class / method added, removed, or modified.
     - Parameters added, removed, renamed, defaults changed, or annotations changed.
     - Return type annotations modified or added.
     - Decorators modified, added, or removed.
     - Docstrings altered or missing.
     - Meaningful body modifications vs. formatting changes.
3. **Noise Reduction & Impact Scoring**:
   - Whitespace, indentation, and formatting changes are classified as `DocumentationImpact.NONE` and filtered from triggering hallucination-prone generation.
   - Evaluates impact objectively into `NONE`, `LOW`, `MEDIUM`, or `HIGH` with confidence scores.
   - Outputs standardized, strongly typed `ChangeRecord` models.

### 2.2 Phase 2 Accomplishments: Grounded Generation & Validation
Phase 2 integrated generative intelligence strictly constrained by the deterministic facts from Phase 1:

1. **Context Assembly (`docsentry/generation/context_builder.py`)**:
   - Assembles a `DocumentationContext` containing exact structural deltas (old signature, new signature, specific added/removed parameters, return types, impact level, and actual source code).
   - Prevents the LLM from having to "guess" what changed.
2. **Provider-Agnostic LLM Architecture (`docsentry/llm/`)**:
   - Defined abstract base class `LLMProvider` with error handling (`LLMTimeoutError`, `LLMRateLimitError`, `LLMAuthError`).
   - **`MockProvider`**: Complete deterministic mock provider generating valid structured JSON docstrings for offline development, CI/CD, and testing without requiring API keys or internet access.
   - **`GroqProvider`**: Production-ready client utilizing Groq's high-speed inference API (Llama 3 / Mixtral models) with exponential backoff retries and JSON mode.
   - **`ProviderFactory`**: Dynamic provider resolution driven by environment variables (`LLM_PROVIDER=mock|groq`) or CLI flags.
3. **Deterministic Output Validation (`docsentry/validation/documentation.py`)**:
   - Implemented `DocumentationValidator` executing 5 deterministic rules against LLM outputs:
     - **Rule 1 (Parameter Completeness):** Verifies that every parameter present in the new AST signature is documented.
     - **Rule 2 (No Phantom/Hallucinated Parameters):** Flags any parameter mentioned in the docstring that does not exist in the code AST.
     - **Rule 3 (Return Annotation Consistency):** Enforces return documentation if the code has a return annotation (unless returning `None`).
     - **Rule 4 (Non-Empty Content):** Ensures summary and descriptions are substantive and non-empty.
     - **Rule 5 (Symbol Integrity):** Confirms the documentation corresponds to the requested symbol name.
4. **FastAPI Application (`docsentry/app/`)**:
   - `GET /health`: Health and phase status check.
   - `POST /analyze`: Phase 1 endpoint returning structural change records and impact summaries.
   - `POST /generate-docs`: Generates and validates documentation for an individual `ChangeRecord`.
   - `POST /analyze-and-generate`: Full end-to-end pipeline receiving before/after file maps and returning detected changes, generated docstrings, and validation check breakdowns.
5. **Unified CLI Tool (`scripts/demo.py`)**:
   - Subcommands for `analyze`, `generate`, and `analyze-and-generate`.
6. **Automated Test Suite (`tests/`)**:
   - **19/19 tests passing** across `test_phase1.py` and `test_phase2.py`, validating AST parsing, noise filtering, prompt schema conformity, validation rules, error traps, and API endpoints.

---

## 3. What We Need From You Before Implementing Phase 3

Before proceeding with Phase 3 (**Critic, Refinement Loop, Code Patching, GitHub PR Automation & Dashboard**), please review and decide on the following requirements:

### 3.1 GitHub Access & Configuration
*Phase 3 will automatically create branches, commit synchronized code, and open Pull Requests.*
- [ ] **GitHub Personal Access Token (PAT) or GitHub App**: A token with `repo` scope permissions (to create branches, commit files, and open Pull Requests).
- [ ] **Target Repository Details**: Target GitHub repository `owner/repo` (e.g. `your-username/Doc_Sentry_Demo`) for testing live PR creation.
- [ ] **Branching Strategy**: Confirm preferred automated branch naming format (e.g., `docsentry/sync-<symbol>-<timestamp>`).

### 3.2 Live LLM Provider Credentials (for Critic & Real Generation)
- [ ] **Groq API Key**: If you wish to run the Phase 3 Critic and live generation with real LLMs, provide a valid `GROQ_API_KEY` in `.env`.
- [ ] *(Note: Phase 3 will continue to provide full MockProvider support so you can test all features offline even without an API key).*

### 3.3 Code Modification Strategy (Patching Engine)
*To ship docstrings, DocSentry must inject the generated docstring back into the original Python file.*
- [ ] **Dependency Preference (`libcst` vs. Standard AST)**:
  - *(Recommended)* We propose using **`libcst` (LibCST)**: LibCST allows modifying the docstring in the syntax tree while 100% preserving existing code formatting, comments, and whitespace in the rest of the file.
  - Please confirm if adding `libcst` to `requirements.txt` is acceptable.

### 3.4 Dashboard Technology Preference
*Phase 3 requires a dashboard to visualize synchronization state, validation metrics, critic scores, and PR statuses.*
- [ ] **Dashboard Format**:
  - *(Recommended)* **FastAPI Server-Rendered UI**: Built using Jinja2 templates and vanilla CSS/modern HTML served directly from the FastAPI backend. This avoids heavy node/npm dependencies, stays lightweight, and runs out of the box with `uvicorn`.
  - Alternatively, a lightweight Single Page Application (HTML + JavaScript).

### 3.5 Refinement Bounds
- [ ] **Max Critic Retries**: Default is set to **2 attempts** (`MAX_REFINEMENT_ATTEMPTS = 2`). If the critic fails twice, the change is flagged for `HUMAN_REVIEW_REQUIRED`. Please confirm if 2 attempts fits your workflow.

---

## 4. Steps and Instructions to Demonstrate the Project

You can run and demonstrate the completed Phase 1 and Phase 2 features locally using either the Command Line Interface (CLI) or the interactive FastAPI Swagger UI.

### 4.1 Prerequisites & Environment Setup
1. **Open PowerShell / Terminal** in the project root:
   ```powershell
   cd c:\Users\ycher\Desktop\MY_Mini_Project\Doc_Sentry
   ```

2. **Activate the Virtual Environment**:
   ```powershell
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   ```

3. **Verify Environment Configuration**:
   Check `.env` (or copy `.env.example` to `.env`). For offline demonstration, the default is already set to `mock`:
   ```ini
   LLM_PROVIDER=mock
   # Optional: set GROQ_API_KEY=your_key and LLM_PROVIDER=groq for live LLM generation
   ```

---

### 4.2 Running the Automated Test Suite
To demonstrate that all AST analysis, change detection, generation schemas, and validation rules pass:
```powershell
pytest -v
```
*Expected Output: 19 tests passed (100% success).*

---

### 4.3 Demonstrating via CLI (`scripts/demo.py`)
DocSentry includes a sample before/after repository in `sample_repo/`:
- `sample_repo/before/calculator.py`: Functions with outdated docstrings.
- `sample_repo/after/calculator.py`: Functions where parameter `tax` was added to `calculate_total`, parameter `reason` was added to `Order.apply_discount`, and return types were updated.

#### Demo 1: Phase 1 AST Change Detection
Detects structural code changes between states without invoking any LLM:
```powershell
python scripts/demo.py analyze sample_repo
```
*Output: Structured JSON displaying changed symbols (`calculate_total`, `Order.apply_discount`), detected change types (`parameter_changed`, `return_annotation_changed`), and impact level (`HIGH`).*

#### Demo 2: Phase 1 + Phase 2 End-to-End Pipeline (Mock Mode)
Runs AST change detection, builds grounded context, generates updated docstrings, and validates them against the code facts:
```powershell
python scripts/demo.py analyze-and-generate sample_repo
```
*Output: Summary of detected changes, generated docstring summaries, and validation checklist verifying that all parameters are accounted for and no phantom parameters exist.*

#### Demo 3: Live LLM Generation (Groq Mode)
*(Requires `GROQ_API_KEY` in `.env`)*:
```powershell
python scripts/demo.py analyze-and-generate sample_repo --provider groq
```

---

### 4.4 Demonstrating via FastAPI & Swagger UI
DocSentry exposes an interactive API to integrate with developer tooling or IDEs.

1. **Start the API Server**:
   ```powershell
   uvicorn docsentry.app.main:app --reload --port 8000
   ```

2. **Open the Interactive Documentation**:
   Navigate in your browser to:
   ```
   http://127.0.0.1:8000/docs
   ```

3. **Interactive Endpoints to Test**:
   - **`GET /health`**: Returns system status and current active phase (`"phase": "2"`).
   - **`POST /analyze`**:
     Request body:
     ```json
     {
       "repo_path": "sample_repo"
     }
     ```
   - **`POST /analyze-and-generate`**:
     Provide the before and after file code to see real-time AST detection, doc generation, and validation:
     ```json
     {
       "before_files": {
         "calc.py": "def calculate_total(price, quantity):\n    '''Calculate total.'''\n    return price * quantity"
       },
       "after_files": {
         "calc.py": "def calculate_total(price, quantity, tax=0.0) -> float:\n    '''Calculate total.'''\n    return price * quantity * (1 + tax)"
       },
       "provider_name": "mock"
     }
     ```
     Execute to receive the generated documentation and validation pass flags.

---

## 5. Implementation Plan for Phase 3

Phase 3 completes the final stages of the DocSentry vision: **Critic & Refinement Loop**, **Safe Source Code Patching**, **GitHub PR Automation**, and the **Interactive Synchronization Dashboard**.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 PHASE 3 WORKFLOW                                       │
│                                                                                        │
│  Phase 2 Output                                                                        │
│  (Doc + Validation) ──> Critic Evaluation ──[Fail]──> Bounded Refinement (Max 2)       │
│                                │                               │                       │
│                             [Pass]                      [Exhausted]                    │
│                                │                               │                       │
│                                ▼                               ▼                       │
│                         Patch Source Code            Flag for Human Review             │
│                         (LibCST Injector)                      │                       │
│                                │                               ▼                       │
│                                ▼                        Log to Dashboard               │
│                        GitHub PR Automation                                            │
│                      (Branch, Commit, PR Open)                                         │
│                                │                                                       │
│                                ▼                                                       │
│                         Web Dashboard                                                  │
│                     (Track, Audit, Inspect)                                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### Milestone 3.1: LLM Critic & Automated Refinement Engine (`docsentry/critic/`)
*Goal: Provide semantic quality assurance beyond deterministic rule validation.*
- **Critic Schema & Prompts (`critic/schemas.py`, `critic/prompts.py`)**:
  - Evaluate whether the generated summary accurately explains the semantic intention of the code changes without making unsupported behavioral claims.
  - Return structured assessment: `passed: bool`, `score: float (0.0-1.0)`, `critique: str`, and `suggested_improvements: list[str]`.
- **Refinement Loop Orchestrator (`generation/refiner.py`)**:
  - Executes the feedback loop: Generate $\rightarrow$ Deterministic Validate $\rightarrow$ Critic Review.
  - If validation or critic fails, feed the specific errors/critique back into the LLM context and regenerate.
  - Bound by `MAX_REFINEMENT_ATTEMPTS = 2`. If failed after 2 retries, set `status = "HUMAN_REVIEW_REQUIRED"`.
- **Mock & Groq Critic Support**: Ensure offline testability with `MockCritic` alongside `GroqCritic`.

### Milestone 3.2: AST-Preserving Code Patching Engine (`docsentry/patching/`)
*Goal: Safely inject generated docstrings back into source files without altering logic or formatting.*
- **LibCST Docstring Transformer (`patching/docstring_injector.py`)**:
  - Parse source code into a Concrete Syntax Tree.
  - Locate target function or class by qualified name (`module.ClassName.method_name`).
  - Replace or insert the new docstring node with proper indentation and docstring formatting.
  - Guarantee zero modification to function bodies, comments, or imports.
- **Dry-Run & Diff Preview (`patching/diff_preview.py`)**:
  - Generate unified diffs (`git diff` style) to show developers exactly what lines changed prior to committing.

### Milestone 3.3: GitHub Automation Service (`docsentry/github/`)
*Goal: Automatically commit synchronized documentation and open developer-friendly Pull Requests.*
- **GitHub Client Service (`github/client.py`)**:
  - Integration with GitHub REST API via `httpx` (async).
  - Actions:
    1. Check repository connectivity and permissions.
    2. Create dedicated branch (e.g. `docsentry/doc-sync-<timestamp>`).
    3. Commit patched documentation files.
    4. Open Pull Request to base branch (`main`/`master`).
- **PR Description Generator (`github/pr_formatter.py`)**:
  - Automatically compose a structured PR body containing:
    - Summary of AST structural changes detected.
    - Impact level breakdown.
    - Deterministic validation check results table.
    - Critic review score and rationale.

### Milestone 3.4: Web Synchronization Dashboard (`docsentry/app/dashboard/`)
*Goal: Provide a clean, intuitive interface for developers to inspect repository health and trigger syncs.*
- **FastAPI UI Routes (`docsentry/app/routes/dashboard.py`)**:
  - Clean server-rendered HTML/vanilla CSS dashboard.
- **Key Dashboard Views**:
  - **Overview Metrics**: Total symbols scanned, drift percentage, high-impact changes detected.
  - **Change Audit View**: Interactive diff viewer showing old vs. new code alongside generated docstrings.
  - **Critic & Validation Badges**: Clear visual status indicators (`Valid`, `Critic Passed`, `Human Review Required`).
  - **One-Click PR Action**: Button to trigger GitHub PR creation directly from the dashboard.

### Milestone 3.5: Testing & Verification
- Unit tests for Critic pass/fail and refinement iteration bounds.
- Unit tests for LibCST docstring injection and syntax preservation.
- Mocked GitHub API tests for branch creation and PR opening.
- End-to-end integration test from code change to simulated PR creation.

---

## 6. Summary & Readiness

The DocSentry project has established a solid, verified foundation across **Phase 1** and **Phase 2**:
- The deterministic core reliably extracts symbols and classifies code changes.
- The generation pipeline adheres strictly to AST facts and produces structured documentation.
- The deterministic validation engine catches hallucinations and omissions before they reach the user.

With user alignment on the items outlined in **Section 3**, the system is primed for the execution of **Phase 3** to deliver the complete, automated synchronization agent.
