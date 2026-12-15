# AI College Knowledge Assistant (`ai-college-knowledge-assistant`)

A production-grade, full-stack Retrieval-Augmented Generation (RAG) web application with a responsive dark/light academic SaaS dashboard for university regulations, syllabi, exam timetables, student academic calculators, live retrieval telemetry, SQLite chat persistence, and one-click Study Brief exports.

---

## Key Features

- **Grounded Hybrid RAG Engine (`src/services/rag_engine.py`)**:
  - Combines 384-dimensional local semantic embeddings (`numpy` / optional `faiss`) with BM25 keyword scoring and academic synonym expansion.
  - Strict anti-hallucination guardrails: answers strictly from indexed college documents with exact `[Source, Page X]` citations, or clearly states when no verified information exists in the selected department/semester scope.
- **Document Ingestion & Knowledge Base Manager (`src/services/ingestion.py`)**:
  - Parses PDF (`PyMuPDF` / `pypdf`), TXT, and Markdown files with overlapping chunking and rich metadata (`filename`, `page`, `department`, `category`, `semester`).
  - Interactive upload, filtering, re-indexing, and chunk inspection directly in the dashboard.
- **Interactive Right-Hand Citation & Document Preview Drawer**:
  - Clicking any `[Source, Page X]` badge highlights the exact source excerpt, relevance score, page number, department, and semester tags.
- **Academic Intelligence Tools (`src/services/academic_tools.py`)**:
  - **SGPA & CGPA Calculator**: 10-point CBCS credit-weighted calculation (`O=10` to `F=0`) with dual percentage conversions (`(GPA - 0.75) * 10` and `GPA * 9.5`).
  - **Attendance Eligibility Tracker**: Evaluates current attendance against 75% mandatory SEE and 85% distinction thresholds, computing exact classes needed or safe bunkable classes.
  - **Exam & Deadline Countdowns**: Parses structured dates from `data/raw/exam_schedule_2026.md` into live countdown cards.
- **Live Analytics & Audit Telemetry (`src/services/analytics.py`)**:
  - Real-time document, chunk, query count, average retrieval confidence, guardrail trigger count, and recent query audit logs.
- **SQLite Session Persistence & Study Brief Export (`src/services/chat_store.py`)**:
  - Persistent multi-session chat history in SQLite (`data/assistant.db`), session switching/clearing, keyboard shortcuts (`Enter` to send, `Shift+Enter` for newline, `Ctrl+K` to focus), and one-click `.md` Study Brief downloads.

---

## Architecture Overview

```text
ai-college-knowledge-assistant/
├── src/
│   ├── main.py                  # FastAPI application factory & dashboard entrypoint
│   ├── core/
│   │   └── config.py            # Pydantic settings & workspace paths
│   ├── api/
│   │   ├── health.py            # GET /api/health
│   │   ├── documents.py         # Upload, list, chunk inspection, reindex
│   │   ├── chat.py              # Grounded RAG chat, SQLite sessions, Markdown export
│   │   ├── tools.py             # SGPA, CGPA, attendance, exam countdowns
│   │   └── analytics.py         # Live telemetry & query logs
│   └── services/
│       ├── ingestion.py         # PDF/TXT/MD parsing & overlapping chunker
│       ├── rag_engine.py        # Hybrid semantic + BM25 search & guardrails
│       ├── academic_tools.py    # GPA, attendance, and schedule countdown logic
│       ├── analytics.py         # Query metrics & audit log persistence
│       └── chat_store.py        # SQLite session/message store & Study Brief exporter
├── templates/
│   └── index.html               # Academic SaaS dashboard UI
├── static/
│   ├── css/styles.css           # Dark/light responsive theme & layout
│   └── js/app.js                # Dashboard state, sessions, calculators & drawer
├── data/
│   └── raw/                     # Sample college documents (MD/TXT/PDF)
├── tests/
│   ├── test_health.py
│   ├── test_ingestion.py
│   ├── test_rag.py
│   ├── test_tools.py
│   └── test_sessions_export.py
├── AGENTS.md
├── requirements.txt
└── .env.example
```

---

## Quick Start

```bash
python -m venv venv

# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn src.main:app --reload
```

Open `http://127.0.0.1:8000` in your browser.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service status, version, phase, and indexed document/chunk counts |
| `GET` | `/api/documents` | List indexed documents (`?department=...&semester=...`) |
| `POST` | `/api/documents/upload` | Upload & index PDF/TXT/MD file with metadata |
| `GET` | `/api/documents/{filename}/chunks` | Inspect extracted chunks and metadata |
| `POST` | `/api/documents/reindex` | Re-scan and re-index `data/raw/` |
| `POST` | `/api/chat` | Ask a scoped question; persists turn & returns grounded `[Source, Page X]` citations |
| `GET` | `/api/chat/sessions` | List saved SQLite chat sessions |
| `POST` | `/api/chat/sessions` | Create a new chat session |
| `GET` | `/api/chat/sessions/{id}` | Retrieve full messages & citations for a session |
| `DELETE` | `/api/chat/sessions/{id}` | Delete a single session |
| `DELETE` | `/api/chat/sessions` | Clear all saved chat sessions |
| `GET` | `/api/chat/export` | Download formatted `.md` Study Brief (`?session_id=...`) |
| `POST` | `/api/tools/sgpa` | Compute credit-weighted SGPA & percentages |
| `POST` | `/api/tools/cgpa` | Compute cumulative CGPA across semesters |
| `POST` | `/api/tools/attendance` | Evaluate 75% / 85% attendance eligibility & class counts |
| `GET` | `/api/tools/countdowns` | List exam & academic deadline countdowns |
| `GET` | `/api/analytics` | Live telemetry & recent query audit logs |

---

## Running Tests

```bash
pytest -v
```
