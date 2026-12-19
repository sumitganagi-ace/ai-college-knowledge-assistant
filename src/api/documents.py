
"""Document upload, listing, chunk inspection, PDF viewing, and re-indexing endpoints."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from src.core.config import get_settings
from src.services.ingestion import (
    SUPPORTED_EXTENSIONS,
    DocumentChunk,
    DocumentRecord,
    IngestionService,
    KnowledgeBaseSummary,
    sanitize_filename,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])


@lru_cache
def get_ingestion_service() -> IngestionService:
    """Return a cached IngestionService initialized with staged raw documents."""
    service = IngestionService(settings=get_settings())
    service.ingest_raw_directory(force=False)
    return service


class UploadResponse(BaseModel):
    """Response schema for document upload and indexing."""

    message: str
    document: DocumentRecord


class DocumentChunksResponse(BaseModel):
    """Response schema for inspecting chunks of an indexed document."""

    filename: str
    chunk_count: int
    chunks: list[DocumentChunk]


class ReindexResponse(BaseModel):
    """Response schema for directory re-indexing."""

    indexed_count: int
    total_documents: int
    total_chunks: int


@router.get("", response_model=KnowledgeBaseSummary)
async def list_documents(
    department: str | None = Query(default=None),
    semester: str | None = Query(default=None),
) -> KnowledgeBaseSummary:
    """List indexed college documents and chunk counts."""
    service = get_ingestion_service()
    return service.list_documents(department=department, semester=semester)


@router.get("/{filename}/file")
async def open_document_file(filename: str):
    """Serve an indexed PDF so citations can open the original page."""

    safe_name = sanitize_filename(filename)

    if safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    service = get_ingestion_service()

    if safe_name not in service._documents:
        raise HTTPException(status_code=404, detail="Document not found.")

    settings = get_settings()
    raw_dir = settings.raw_data_dir.resolve()
    file_path = (settings.raw_data_dir / safe_name).resolve()

    if file_path.parent != raw_dir or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original document file not found.",
        )

    if file_path.suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Original page navigation is supported for PDF files only.",
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"'
        },
    )


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    department: str = Form(default="GENERAL"),
    category: str = Form(default="general"),
    semester: str = Form(default="all"),
) -> UploadResponse:
    """Upload a PDF, TXT, or Markdown file and index its chunks."""

    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    safe_name = sanitize_filename(file.filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    settings = get_settings()
    settings.raw_data_dir.mkdir(parents=True, exist_ok=True)

    target_path = settings.raw_data_dir / safe_name
    target_path.write_bytes(content)

    service = get_ingestion_service()

    try:
        record = service.ingest_file(
            target_path,
            department=department,
            category=category,
            semester=semester,
        )
    except ValueError as exc:
        if target_path.exists():
            target_path.unlink()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    from src.api.chat import get_rag_engine

    get_rag_engine().refresh_index()

    return UploadResponse(
        message=f"Indexed '{record.filename}' into {record.chunk_count} chunks.",
        document=record,
    )


@router.get("/{filename}/chunks", response_model=DocumentChunksResponse)
async def inspect_document_chunks(filename: str) -> DocumentChunksResponse:
    """Return all indexed chunks and metadata for a given document."""

    service = get_ingestion_service()
    chunks = service.get_document_chunks(filename)

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail=f"Document '{filename}' not found in index.",
        )

    return DocumentChunksResponse(
        filename=filename,
        chunk_count=len(chunks),
        chunks=chunks,
    )


@router.post("/reindex", response_model=ReindexResponse)
async def reindex_raw_documents() -> ReindexResponse:
    """Force re-indexing of all supported files under data/raw/."""

    service = get_ingestion_service()
    refreshed = service.ingest_raw_directory(force=True)

    from src.api.chat import get_rag_engine

    get_rag_engine().refresh_index()

    summary = service.list_documents()

    return ReindexResponse(
        indexed_count=len(refreshed),
        total_documents=summary.total_documents,
        total_chunks=summary.total_chunks,
    )
