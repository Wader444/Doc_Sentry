# Current web release

Start with [add.md](add.md) for the browser workbench, Python CLI, Docker image, optional model configuration, and instructor demonstration. The sections below describe the original Phase 1 and Phase 2 developer API.

# DocSentry 🛡️

> **AST-Aware Agent for Automated Code–Documentation Synchronization**

DocSentry detects and eliminates **documentation drift**: the condition where source code changes (e.g., arguments added, types modified, signatures updated), but documentation (docstrings, API docs) remains stale.

---

## 💡 Core Philosophy

> **"AST first. LLM second. Validation before automation."**

Traditional AI documentation tools send raw diffs to an LLM and ask it to guess what changed, frequently leading to hallucinated arguments, missing parameters, and incorrect types. 

DocSentry decouples deterministic code analysis from generative language modeling:
1. **Deterministic AST Engine:** Extracts structural facts (functions, classes, parameters, return annotations, decorators) and identifies semantic changes.
2. **Impact Analysis:** Distinguishes genuine documentation-impacting changes (`HIGH`, `MEDIUM`) from whitespace or formatting tweaks (`NONE`).
3. **Grounded Generation:** Supplies the LLM with exact, structured change records (`DocumentationContext`).
4. **Deterministic Validation:** Enforces 5 strict validation rules on the generated documentation before it can ever be committed or deployed.

---

## 🚀 The Pipeline

```
┌─────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌────────┐     ┌──────┐
│  Parse  │ ──> │  Detect  │ ──> │ Generate │ ──> │ Validate │ ──> │ Critic │ ──> │ Ship │
└─────────┘     └──────────┘     └──────────┘     └──────────┘     └────────┘     └──────┘
  Phase 1         Phase 1          Phase 2          Phase 2          Phase 3        Phase 3
(AST Engine)   (Change Engine)  (LLM Provider)   (Rule Checks)   (Refinement)   (PR & UI)
```

- **Phase 1 (Complete):** AST parsing, symbol extraction, change detection, impact classification.
- **Phase 2 (Complete):** Grounded LLM generation (`MockProvider` & `GroqProvider`), deterministic validation engine, FastAPI endpoints, and CLI demo runner.
- **Phase 3 (Upcoming):** LLM Critic with bounded refinement, LibCST docstring code injection, GitHub PR automation, and synchronization web dashboard.

---

## 🛠️ Features Implemented (Phase 1 & Phase 2)

- 🔍 **Zero-Dependency AST Engine:** Uses Python's built-in `ast` module to inspect modules, classes, async/sync functions, parameter defaults, and return annotations.
- 🎯 **Noise-Resistant Change Detection:** Completely ignores whitespace, formatting, and non-semantic code changes.
- 📊 **Documentation Impact Scoring:** Categorizes changes into `NONE`, `LOW`, `MEDIUM`, and `HIGH` with confidence ratings.
- 🤖 **Swappable LLM Providers:**
  - `MockProvider`: Generates valid, schema-compliant docstrings offline without API keys or costs.
  - `GroqProvider`: High-throughput, production-ready inference via Groq's API (e.g., Llama 3).
- 🛡️ **Deterministic Validation Layer:**
  - Parameter completeness check (all AST parameters accounted for).
  - Phantom parameter check (flags hallucinated arguments).
  - Return type annotation consistency check.
  - Non-empty content verification.
  - Qualified symbol name match.
- ⚡ **RESTful FastAPI Service:** Endpoints for code analysis, single-change doc generation, and batch analyze-and-generate workflows.
- 🧪 **100% Passing Test Suite:** Comprehensive unit and integration test coverage across all features.

---

## 📦 Project Structure

```
Doc_Sentry/
├── docsentry/
│   ├── app/                    # FastAPI web application & schemas
│   │   ├── main.py
│   │   └── schemas.py
│   ├── ast_engine/             # Python AST parser & symbol models
│   │   ├── models.py
│   │   └── parser.py
│   ├── change_engine/          # Structural change detection & impact analysis
│   │   └── detector.py
│   ├── core/                   # Global configuration & environment settings
│   │   └── config.py
│   ├── generation/             # Context builder & documentation generation
│   │   ├── context_builder.py
│   │   └── generator.py
│   ├── llm/                    # Provider abstraction, Groq & Mock providers
│   │   ├── base.py
│   │   ├── groq_provider.py
│   │   ├── mock_provider.py
│   │   ├── prompts.py
│   │   ├── provider_factory.py
│   │   └── schemas.py
│   └── validation/             # Deterministic validation rules
│       └── documentation.py
├── sample_repo/                # Sample repository showing before/after code changes
│   ├── before/
│   │   └── calculator.py
│   └── after/
│       └── calculator.py
├── scripts/
│   └── demo.py                 # Interactive CLI runner
├── tests/                      # Automated test suite
│   ├── test_phase1.py
│   └── test_phase2.py
├── .env.example
├── pyproject.toml
├── requirements.txt
├── Report.md                   # Full Phase 2 completion report & Phase 3 roadmap
└── README.md
```

---

## ⚡ Quick Start

### 1. Installation

Clone the repository and set up a virtual environment:

```bash
git clone https://github.com/Wader444/Doc_Sentry.git
cd Doc_Sentry

# Create and activate virtual environment
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

By default, `LLM_PROVIDER=mock` is enabled for full offline functionality without needing an API key. To use Groq for live LLM generation:

```ini
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama3-70b-8192
```

---

## 🧪 Running Tests

DocSentry includes an extensive automated test suite covering AST parsing, change classification, prompt generation, and all validation rules:

```bash
pytest -v
```

---

## 💻 CLI Demo

Run the command-line interface on the included `sample_repo` to test the pipeline stages:

### Phase 1: Structural Change Analysis
```bash
python scripts/demo.py analyze sample_repo
```

### Phase 2: Documentation Generation & Validation (Mock Provider)
```bash
python scripts/demo.py generate sample_repo
```

### End-to-End Pipeline (Phase 1 + Phase 2)
```bash
python scripts/demo.py analyze-and-generate sample_repo
```

*(Optional) Run with live Groq LLM:*
```bash
python scripts/demo.py analyze-and-generate sample_repo --provider groq
```

---

## 🌐 Running the FastAPI Server

Launch the API server with auto-reload:

```bash
uvicorn docsentry.app.main:app --reload --port 8000
```

Once running, access the interactive Swagger API documentation at:
🔗 **http://127.0.0.1:8000/docs**

### Available Endpoints:
- `GET /health` — Check service health and current milestone version.
- `POST /analyze` — Detect structural code changes across a repository.
- `POST /generate-docs` — Generate and validate documentation for a single change record.
- `POST /analyze-and-generate` — Full end-to-end analysis and generation pipeline.

---

## 📄 Documentation

For full implementation details, architectural rationale, and the Phase 3 implementation roadmap, see [Report.md](Report.md).

---

## ⚖️ License

MIT License.
