"""Automated tests for document ingestion, chunking, PDF parsing, and KB API."""

from pathlib import Path
from fastapi.testclient import TestClient

from src.core.config import Settings
from src.main import app
from src.services.ingestion import IngestionService, chunk_text, infer_metadata_from_filename


def test_chunk_text_creates_overlapping_chunks() -> None:
    """Verify overlapping chunker preserves continuity across chunk boundaries."""
    long_text = " ".join(f"word{i}" for i in range(180))
    chunks = chunk_text(long_text, chunk_size=250, chunk_overlap=50)
    assert len(chunks) >= 3
    assert all(len(c) <= 250 for c in chunks)
    # Verify overlap: ending words of chunk 0 appear at start of chunk 1
    end_tokens = chunks[0].split()[-3:]
    assert any(tok in chunks[1] for tok in end_tokens)


def test_infer_metadata_from_filename() -> None:
    """Verify automatic department, category, and semester extraction."""
    dept, cat, sem = infer_metadata_from_filename("aiml_syllabus_sem5.md")
    assert dept == "AIML"
    assert cat == "syllabus"
    assert sem == "5"

    dept2, cat2, sem2 = infer_metadata_from_filename("academic_regulations.md")
    assert dept2 == "GENERAL"
    assert cat2 == "regulations"
    assert sem2 == "all"


def _build_minimal_pdf(pages_text: list[str]) -> bytes:
    """Build a valid multi-page PDF byte stream without external C extensions."""
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font (Helvetica)
    page_ids = [4 + i * 2 for i in range(len(pages_text))]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(pages_text)} >>\nendobj\n".encode())
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    for i, text in enumerate(pages_text):
        page_id = 4 + i * 2
        content_id = page_id + 1
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode()
        objects.append(
            f"{page_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\nendobj\n".encode()
        )
        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"endstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())
    return bytes(out)


def test_pdf_and_markdown_ingestion_service(tmp_path: Path) -> None:
    """Verify IngestionService parses both PDF and Markdown with metadata."""
    raw_dir = tmp_path / "raw"
    vec_dir = tmp_path / "vectordb"
    raw_dir.mkdir()
    vec_dir.mkdir()

    pdf_path = raw_dir / "ece_faculty_sem3.pdf"
    pdf_path.write_bytes(
        _build_minimal_pdf(
            [
                "ECE Department Faculty Directory. Dr. Rao handles Signals and Systems.",
                "Lab Coordinator: Prof. Kulkarni, Block D Room 210.",
            ]
        )
    )

    md_path = raw_dir / "notes.md"
    md_path.write_text("Minimum attendance is 75 percent for all courses.", encoding="utf-8")

    settings = Settings(raw_data_dir=raw_dir, vector_store_dir=vec_dir)
    service = IngestionService(settings=settings, chunk_size=200, chunk_overlap=40)
    records = service.ingest_raw_directory()

    assert len(records) == 2
    pdf_chunks = service.get_document_chunks("ece_faculty_sem3.pdf")
    assert len(pdf_chunks) == 2
    assert pdf_chunks[0].page == 1
    assert pdf_chunks[1].page == 2
    assert pdf_chunks[0].department == "ECE"
    assert pdf_chunks[0].category == "faculty"
    assert pdf_chunks[0].semester == "3"


def test_documents_api_list_upload_and_inspect(tmp_path: Path, monkeypatch) -> None:
    """Verify GET /api/documents, POST /api/documents/upload, and chunk inspection API."""
    client = TestClient(app)

    list_res = client.get("/api/documents")
    assert list_res.status_code == 200
    list_payload = list_res.json()
    assert list_payload["total_documents"] >= 4
    assert list_payload["total_chunks"] >= 4
    filenames = {d["filename"] for d in list_payload["documents"]}
    assert {"academic_regulations.md", "aiml_syllabus_sem5.md", "exam_schedule_2026.md"}.issubset(filenames)

    # Inspect chunks for an existing sample document
    chunks_res = client.get("/api/documents/aiml_syllabus_sem5.md/chunks")
    assert chunks_res.status_code == 200
    chunks_payload = chunks_res.json()
    assert chunks_payload["chunk_count"] >= 1
    assert chunks_payload["chunks"][0]["department"] == "AIML"
    assert chunks_payload["chunks"][0]["semester"] == "5"

    # Test file upload using an isolated temporary workspace
    from src.api import documents as docs_api

    isolated_settings = Settings(
        raw_data_dir=tmp_path / "raw",
        vector_store_dir=tmp_path / "vectordb",
    )
    isolated_service = IngestionService(settings=isolated_settings)
    monkeypatch.setattr(docs_api, "get_settings", lambda: isolated_settings)
    monkeypatch.setattr(docs_api, "get_ingestion_service", lambda: isolated_service)

    upload_res = client.post(
        "/api/documents/upload",
        files={"file": ("cs_electives_sem6.txt", b"Cloud Native Systems carries 3 credits in Semester 6.", "text/plain")},
        data={"department": "CSE", "category": "syllabus", "semester": "6"},
    )
    assert upload_res.status_code == 201
    up_data = upload_res.json()
    assert up_data["document"]["filename"] == "cs_electives_sem6.txt"
    assert up_data["document"]["department"] == "CSE"
    assert up_data["document"]["semester"] == "6"
    assert up_data["document"]["chunk_count"] == 1

    # Reject unsupported file extensions
    bad_res = client.post(
        "/api/documents/upload",
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_res.status_code == 400
