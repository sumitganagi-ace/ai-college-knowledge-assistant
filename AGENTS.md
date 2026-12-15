# AGENTS.md — AI College Knowledge Assistant

## Permanent Project Rules

### 1. Tech Stack & Design Standard
- **Backend**: Python 3.11+ using FastAPI, Uvicorn, Pydantic, PyMuPDF (`fitz`), and local vector storage (ChromaDB or FAISS with sentence-transformers / Gemini embeddings).
- **Frontend**: Clean, responsive, dark/light-capable modern academic SaaS dashboard (HTML5, Tailwind CSS via CDN or clean modular CSS, Vanilla JS, Lucide icons) featuring:
  - Left navigation sidebar (`Chat Assistant`, `Knowledge Base Manager`, `Academic Calculators & Tools`, `Analytics & Logs`)
  - Top header bar with department and semester filters
  - KPI summary cards
  - Streaming-style grounded answers
  - Interactive Right-Hand Citation & Document Preview Drawer
- **Architecture**: Modular layout under `src/api/`, `src/core/`, `src/services/`, `static/`, `templates/`, `data/raw/`, and `tests/`.

### 2. Code Quality & Verification
- Every phase must include clean modular code under `src/`, realistic sample college data under `data/raw/`, and automated tests under `tests/`.
- Run `pytest` and verify the FastAPI server boots cleanly before committing.
- Never duplicate logic; keep functions concise, well-documented, and typed.

### 3. Automated Git Workflow
Upon completing and verifying all deliverables of ANY phase, immediately execute:
1. `git status` and ensure `.env`, `venv/`, `__pycache__/`, and local vector DB storage are ignored in `.gitignore`.
2. `git add .`
3. `git commit -m "feat(phase-<N>): <concise professional summary>"`
4. `git push -u origin main`

### 4. Phased Execution
- Complete one phase per turn, verify tests, commit and push to GitHub, report the commit hash and summary, and wait for the user's command to proceed to the next phase.
