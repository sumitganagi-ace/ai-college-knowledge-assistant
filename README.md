# AI College Knowledge Assistant (`ai-college-knowledge-assistant`)

A production-grade, full-stack Retrieval-Augmented Generation (RAG) web application with a modern academic SaaS dashboard for university regulations, syllabi, exam timetables, faculty directories, and student academic tools.

## Architecture Overview

```text
ai-college-knowledge-assistant/
├── src/
│   ├── main.py              # FastAPI application factory & dashboard entrypoint
│   ├── core/
│   │   └── config.py        # Pydantic settings & workspace paths
│   ├── api/
│   │   └── health.py        # System health & readiness endpoints
│   └── services/            # Ingestion, hybrid RAG engine, & academic tools
├── templates/
│   └── index.html           # Academic SaaS dashboard shell
├── static/
│   ├── css/styles.css       # Dark/light responsive theme & layout styles
│   └── js/app.js            # Interactive dashboard state & drawer controller
├── data/
│   └── raw/                 # Source college documents (PDF, TXT, Markdown)
├── tests/
│   └── test_health.py       # Automated pytest verification suite
├── AGENTS.md                # Permanent engineering & git workflow rules
├── requirements.txt
└── .env.example
```

## 5-Phase Roadmap

1. **Phase 1: Repository Initialization, Architecture & Dashboard Shell** *(Current)*
   - FastAPI backend, `/api/health` endpoint, modular folder structure, responsive dark/light SaaS dashboard shell, and automated tests.
2. **Phase 2: Document Ingestion, Metadata Tagging & Knowledge Base UI**
   - Multi-format parser (PDF via PyMuPDF, TXT, Markdown) with overlapping chunking, metadata tagging, sample college docs, and upload/management UI.
3. **Phase 3: Hybrid Vector Store, Grounded RAG Engine & Citation Drawer**
   - Local embeddings + ChromaDB/FAISS hybrid retrieval with strict `[Source, Page X]` grounding and interactive citation preview drawer.
4. **Phase 4: Academic Intelligence Tools & Analytics Dashboard**
   - Credit-weighted SGPA/CGPA & percentage calculator, 75%/85% attendance eligibility tracker, exam countdowns, and live analytics KPIs.
5. **Phase 5: Polish, Export Reports, End-to-End Verification & Final Documentation**
   - SQLite chat persistence, one-click Q&A study brief export, keyboard shortcuts, and full documentation.

## Quick Start (Local Development)

```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn src.main:app --reload
```

Open `http://127.0.0.1:8000` in your browser and `http://127.0.0.1:8000/api/health` for system status.

## Running Tests

```bash
pytest -v
```
