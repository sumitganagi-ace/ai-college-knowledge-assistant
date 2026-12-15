"""Document ingestion, parsing, overlapping chunking, and metadata registry."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from pydantic import BaseModel, Field

from src.core.config import Settings, get_settings

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}
DEFAULT_CHUNK_SIZE = 650
DEFAULT_CHUNK_OVERLAP = 120
LOGICAL_PAGE_CHARS = 1800


class DocumentChunk(BaseModel):
    """Single indexed text chunk with rich source metadata."""

    chunk_id: str
    text: str
    filename: str
    page: int = Field(ge=1)
    department: str
    category: str
    semester: str
    char_count: int


class DocumentRecord(BaseModel):
    """Metadata summary for an ingested document."""

    filename: str
    extension: str
    department: str
    category: str
    semester: str
    page_count: int
    chunk_count: int
    file_size_bytes: int
    indexed_at: str


class KnowledgeBaseSummary(BaseModel):
    """Response schema for listing indexed documents and aggregate counts."""

    total_documents: int
    total_chunks: int
    documents: list[DocumentRecord]


def sanitize_filename(raw_name: str) -> str:
    """Sanitize an uploaded filename to prevent path traversal."""
    name = Path(raw_name).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return cleaned or "uploaded_document.txt"


def normalize_whitespace(text: str) -> str:
    """Collapse excessive blank lines and trailing whitespace while preserving paragraphs."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").splitlines()]
    collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    return collapsed.strip()


def infer_metadata_from_filename(filename: str) -> tuple[str, str, str]:
    """Infer (department, category, semester) defaults from a document's filename."""
    lower = filename.lower()

    department = "GENERAL"
    for dept_token, dept_code in (
        ("aiml", "AIML"),
        ("cse", "CSE"),
        ("ece", "ECE"),
        ("mech", "MECH"),
    ):
        if dept_token in lower:
            department = dept_code
            break

    category = "general"
    if "regulation" in lower or "handbook" in lower or "policy" in lower:
        category = "regulations"
    elif "syllabus" in lower or "curriculum" in lower:
        category = "syllabus"
    elif "exam" in lower or "timetable" in lower or "schedule" in lower:
        category = "exam_schedule"
    elif "faculty" in lower or "directory" in lower:
        category = "faculty"

    sem_match = re.search(r"sem(?:ester)?[_-]?([1-8])", lower)
    semester = sem_match.group(1) if sem_match else "all"
    return department, category, semester


def split_into_logical_pages(text: str, page_chars: int = LOGICAL_PAGE_CHARS) -> list[tuple[int, str]]:
    """Split plain text/Markdown into 1-based logical pages on form-feed or paragraph bounds."""
    cleaned = normalize_whitespace(text)
    if not cleaned:
        return []

    if "\f" in cleaned:
        raw_pages = [normalize_whitespace(p) for p in cleaned.split("\f")]
        return [(idx + 1, p) for idx, p in enumerate(raw_pages) if p]

    if len(cleaned) <= page_chars:
        return [(1, cleaned)]

    pages: list[tuple[int, str]] = []
    paragraphs = cleaned.split("\n\n")
    buffer: list[str] = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para)
        if buffer and current_len + para_len + 2 > page_chars:
            pages.append((len(pages) + 1, "\n\n".join(buffer)))
            buffer = [para]
            current_len = para_len
        else:
            buffer.append(para)
            current_len += para_len + 2

    if buffer:
        pages.append((len(pages) + 1, "\n\n".join(buffer)))
    return pages


def _extract_pdf_pages(file_path: Path) -> list[tuple[int, str]]:
    """Extract PDF pages via PyMuPDF when available, falling back to pypdf."""
    pages: list[tuple[int, str]] = []
    try:
        import fitz  # type: ignore import-not-found

        with fitz.open(file_path) as doc:
            for idx, page in enumerate(doc):
                page_text = normalize_whitespace(page.get_text("text"))
                if page_text:
                    pages.append((idx + 1, page_text))
        return pages
    except (ImportError, OSError):
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        for idx, page in enumerate(reader.pages):
            page_text = normalize_whitespace(page.extract_text() or "")
            if page_text:
                pages.append((idx + 1, page_text))
        return pages


def extract_pages(file_path: Path) -> list[tuple[int, str]]:
    """Extract (1-based page_number, text) tuples from PDF, TXT, or Markdown files."""
    ext = file_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}")

    if ext == ".pdf":
        return _extract_pdf_pages(file_path)

    raw_text = file_path.read_text(encoding="utf-8", errors="replace")
    return split_into_logical_pages(raw_text)


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks snapped cleanly to word boundaries."""
    cleaned = normalize_whitespace(text)
    if not cleaned:
        return []
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            boundary = max(cleaned.rfind("\n", start, end), cleaned.rfind(" ", start, end))
            if boundary > start + int(chunk_size * 0.4):
                end = boundary

        segment = cleaned[start:end].strip()
        if segment:
            chunks.append(segment)

        if end >= text_len:
            break
        next_start = max(end - chunk_overlap, start + 1)
        if next_start < end and next_start > 0 and cleaned[next_start - 1] not in (" ", "\n"):
            space_forward = cleaned.find(" ", next_start, end)
            if space_forward != -1:
                next_start = space_forward + 1
        start = next_start

    return chunks


class IngestionService:
    """Coordinates document parsing, chunking, metadata tagging, and JSON index persistence."""

    def __init__(
        self,
        settings: Settings | None = None,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> None:
        self.settings = settings or get_settings()
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.settings.raw_data_dir.mkdir(parents=True, exist_ok=True)
        self.settings.vector_store_dir.mkdir(parents=True, exist_ok=True)
        self.store_path = self.settings.vector_store_dir / "chunks_store.json"
        self._documents: dict[str, DocumentRecord] = {}
        self._chunks: list[DocumentChunk] = []
        self._load_store()

    def _load_store(self) -> None:
        if not self.store_path.exists():
            return
        try:
            payload = json.loads(self.store_path.read_text(encoding="utf-8"))
            self._documents = {
                name: DocumentRecord(**doc)
                for name, doc in payload.get("documents", {}).items()
            }
            self._chunks = [DocumentChunk(**item) for item in payload.get("chunks", [])]
        except (json.JSONDecodeError, ValueError):
            self._documents = {}
            self._chunks = []

    def _save_store(self) -> None:
        payload = {
            "documents": {name: doc.model_dump() for name, doc in self._documents.items()},
            "chunks": [chunk.model_dump() for chunk in self._chunks],
        }
        self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def ingest_file(
        self,
        file_path: Path,
        department: str | None = None,
        category: str | None = None,
        semester: str | None = None,
    ) -> DocumentRecord:
        """Parse and index a single PDF, TXT, or Markdown file with metadata."""
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        inferred_dept, inferred_cat, inferred_sem = infer_metadata_from_filename(file_path.name)
        resolved_dept = (department or inferred_dept).strip().upper()
        resolved_cat = (category or inferred_cat).strip().lower()
        resolved_sem = (semester or inferred_sem).strip().lower()

        pages = extract_pages(file_path)
        if not pages:
            raise ValueError(f"No extractable text found in '{file_path.name}'.")

        new_chunks: list[DocumentChunk] = []
        for page_num, page_text in pages:
            segments = chunk_text(page_text, self.chunk_size, self.chunk_overlap)
            for idx, segment in enumerate(segments):
                new_chunks.append(
                    DocumentChunk(
                        chunk_id=f"{file_path.name}::p{page_num}::c{idx}",
                        text=segment,
                        filename=file_path.name,
                        page=page_num,
                        department=resolved_dept,
                        category=resolved_cat,
                        semester=resolved_sem,
                        char_count=len(segment),
                    )
                )

        record = DocumentRecord(
            filename=file_path.name,
            extension=file_path.suffix.lower(),
            department=resolved_dept,
            category=resolved_cat,
            semester=resolved_sem,
            page_count=len(pages),
            chunk_count=len(new_chunks),
            file_size_bytes=file_path.stat().st_size,
            indexed_at=datetime.now(timezone.utc).isoformat(),
        )

        self._chunks = [c for c in self._chunks if c.filename != file_path.name] + new_chunks
        self._documents[file_path.name] = record
        self._save_store()
        return record

    def ingest_raw_directory(self, force: bool = False) -> list[DocumentRecord]:
        """Index supported files in data/raw/ if not already indexed (or all if force=True)."""
        ingested: list[DocumentRecord] = []
        raw_files: Iterable[Path] = sorted(self.settings.raw_data_dir.iterdir())
        for path in raw_files:
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if not force and path.name in self._documents:
                continue
            ingested.append(self.ingest_file(path))
        return ingested

    def list_documents(
        self,
        department: str | None = None,
        semester: str | None = None,
    ) -> KnowledgeBaseSummary:
        """Return indexed documents and chunk totals, optionally filtered."""
        dept_filter = department.strip().upper() if department and department.lower() != "all" else None
        sem_filter = semester.strip().lower() if semester and semester.lower() != "all" else None

        docs = [
            doc
            for doc in self._documents.values()
            if (not dept_filter or doc.department in (dept_filter, "GENERAL"))
            and (not sem_filter or doc.semester in (sem_filter, "all"))
        ]
        docs.sort(key=lambda d: d.filename.lower())
        total_chunks = sum(doc.chunk_count for doc in docs)
        return KnowledgeBaseSummary(
            total_documents=len(docs),
            total_chunks=total_chunks,
            documents=docs,
        )

    def get_document_chunks(self, filename: str) -> list[DocumentChunk]:
        """Return all indexed chunks belonging to a specific filename."""
        return [chunk for chunk in self._chunks if chunk.filename == filename]

    def get_all_chunks(
        self,
        department: str | None = None,
        semester: str | None = None,
    ) -> list[DocumentChunk]:
        """Return indexed chunks matching optional department and semester scopes."""
        dept_filter = department.strip().upper() if department and department.lower() != "all" else None
        sem_filter = semester.strip().lower() if semester and semester.lower() != "all" else None

        return [
            chunk
            for chunk in self._chunks
            if (not dept_filter or chunk.department in (dept_filter, "GENERAL"))
            and (not sem_filter or chunk.semester in (sem_filter, "all"))
        ]

    def delete_document(self, filename: str) -> bool:
        """Remove a document and its chunks from the index (and raw file if present)."""
        existed = filename in self._documents
        self._documents.pop(filename, None)
        self._chunks = [c for c in self._chunks if c.filename != filename]
        raw_path = self.settings.raw_data_dir / sanitize_filename(filename)
        if raw_path.exists():
            raw_path.unlink()
        self._save_store()
        return existed
