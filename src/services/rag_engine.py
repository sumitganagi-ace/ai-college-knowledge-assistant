"""Hybrid Vector Store & Grounded RAG Engine with strict citation guardrails."""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Sequence

import numpy as np
from pydantic import BaseModel, Field

from src.core.config import Settings, get_settings
from src.services.ingestion import DocumentChunk, IngestionService

EMBEDDING_DIM = 384
MIN_HYBRID_SCORE = 0.20

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "our", "please", "tell", "that", "the", "their", "this", "to",
    "what", "when", "where", "which", "who", "will", "with", "you", "your",
}

ACADEMIC_SYNONYMS: dict[str, tuple[str, ...]] = {
    "attendance": ("present", "presence", "condonation", "detained", "regularity"),
    "exam": ("examination", "test", "timetable", "schedule", "hall", "see", "cie"),
    "grade": ("grading", "cgpa", "sgpa", "cbcs", "points", "marks", "percentage"),
    "syllabus": ("course", "credits", "unit", "curriculum", "subject"),
    "faculty": ("professor", "coordinator", "dr", "prof", "teacher", "office"),
    "pass": ("passing", "minimum", "fail", "backlog"),
}


class CitationItem(BaseModel):
    """Structured citation metadata returned for the Right-Hand Citation Drawer."""

    chunk_id: str
    source: str
    page: int
    department: str
    category: str
    semester: str
    score: float
    snippet: str


class ChatQueryRequest(BaseModel):
    """Request schema for POST /api/chat."""

    question: str = Field(min_length=1, max_length=2000)
    department: str = Field(default="all")
    semester: str = Field(default="all")
    top_k: int = Field(default=4, ge=1, le=10)
    session_id: str | None = Field(default=None)


class ChatQueryResponse(BaseModel):
    """Response schema for grounded RAG answers and citations."""

    session_id: str = ""
    question: str
    answer: str
    grounded: bool
    confidence: float
    department_scope: str
    semester_scope: str
    citations: list[CitationItem]


def tokenize(text: str) -> list[str]:
    """Extract normalized alphanumeric tokens, stripping common stopwords."""
    raw = re.findall(r"[a-z0-9]+", text.lower())
    return [tok for tok in raw if len(tok) > 1 and tok not in STOPWORDS]


def expand_tokens_with_synonyms(tokens: Sequence[str]) -> list[str]:
    """Expand query/document tokens with domain-specific academic synonyms."""
    expanded = list(tokens)
    for tok in tokens:
        if tok in ACADEMIC_SYNONYMS:
            expanded.extend(ACADEMIC_SYNONYMS[tok])
        for canonical, variants in ACADEMIC_SYNONYMS.items():
            if tok in variants:
                expanded.append(canonical)
    return expanded


def _stable_hash_index(feature: str, dim: int = EMBEDDING_DIM) -> tuple[int, float]:
    """Map a string feature deterministically to an index and signed projection."""
    h = 2166136261
    for ch in feature.encode("utf-8"):
        h ^= ch
        h = (h * 16777619) & 0xFFFFFFFF
    idx = h % dim
    sign = 1.0 if ((h >> 16) & 1) == 0 else -1.0
    return idx, sign


class LocalSemanticEmbedder:
    """Deterministic local 384-dim L2-normalized semantic feature embedder."""

    def __init__(self, dim: int = EMBEDDING_DIM) -> None:
        self.dim = dim

    def embed_text(self, text: str) -> np.ndarray:
        """Encode text into a normalized float32 embedding vector."""
        vec = np.zeros(self.dim, dtype=np.float32)
        tokens = expand_tokens_with_synonyms(tokenize(text))
        if not tokens:
            return vec

        # Word unigrams
        for tok in tokens:
            idx, sign = _stable_hash_index(f"w:{tok}", self.dim)
            vec[idx] += sign * 1.0

        # Word bigrams
        for i in range(len(tokens) - 1):
            idx, sign = _stable_hash_index(f"bg:{tokens[i]}_{tokens[i + 1]}", self.dim)
            vec[idx] += sign * 0.8

        # Character trigrams for morphological matching (e.g., exam / examination)
        joined = " ".join(tokens)
        for i in range(max(0, len(joined) - 2)):
            trigram = joined[i : i + 3]
            idx, sign = _stable_hash_index(f"c:{trigram}", self.dim)
            vec[idx] += sign * 0.25

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec

    def embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        """Encode multiple texts into a 2D (N, dim) float32 matrix."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self.embed_text(t) for t in texts])


class HybridVectorStore:
    """Persistent hybrid semantic + BM25 vector store backed by numpy/FAISS."""

    def __init__(self, vector_store_dir: Path, embedder: LocalSemanticEmbedder | None = None) -> None:
        self.vector_store_dir = vector_store_dir
        self.vector_store_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.vector_store_dir / "embeddings.npz"
        self.embedder = embedder or LocalSemanticEmbedder()
        self._chunks: list[DocumentChunk] = []
        self._embeddings: np.ndarray = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        self._idf: dict[str, float] = {}
        self._doc_term_freqs: list[Counter[str]] = []
        self._avg_dl: float = 1.0
        self._faiss_index = None

    def rebuild(self, chunks: list[DocumentChunk]) -> None:
        """Compute embeddings, IDF statistics, and persist the vector index."""
        self._chunks = list(chunks)
        texts = [f"{c.filename} {c.department} {c.category} {c.text}" for c in self._chunks]
        self._embeddings = self.embedder.embed_batch(texts)

        self._doc_term_freqs = []
        df: Counter[str] = Counter()
        total_len = 0
        for c in self._chunks:
            toks = tokenize(f"{c.filename} {c.text}")
            tf = Counter(toks)
            self._doc_term_freqs.append(tf)
            total_len += len(toks)
            for term in tf:
                df[term] += 1

        n_docs = max(len(self._chunks), 1)
        self._avg_dl = max(total_len / n_docs, 1.0)
        self._idf = {
            term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for term, freq in df.items()
        }

        if len(self._chunks) > 0:
            np.savez_compressed(self.index_path, embeddings=self._embeddings)
        self._build_optional_faiss_index()

    def _build_optional_faiss_index(self) -> None:
        """Build an optional FAISS inner-product index when faiss DLLs are permitted."""
        self._faiss_index = None
        if len(self._chunks) == 0:
            return
        try:
            import faiss  # type: ignore import-not-found

            index = faiss.IndexFlatIP(EMBEDDING_DIM)
            index.add(self._embeddings.astype(np.float32))
            self._faiss_index = index
        except (ImportError, OSError):
            self._faiss_index = None

    def _bm25_scores(self, query_tokens: list[str], candidate_indices: list[int]) -> list[float]:
        """Compute normalized BM25 keyword scores across candidate chunk indices."""
        if not query_tokens or not candidate_indices:
            return [0.0 for _ in candidate_indices]

        k1 = 1.5
        b = 0.75
        raw_scores: list[float] = []
        for idx in candidate_indices:
            tf_map = self._doc_term_freqs[idx]
            dl = max(sum(tf_map.values()), 1)
            score = 0.0
            for q_tok in query_tokens:
                if q_tok not in tf_map:
                    continue
                tf = tf_map[q_tok]
                idf = self._idf.get(q_tok, 0.5)
                denom = tf + k1 * (1.0 - b + b * (dl / self._avg_dl))
                score += idf * ((tf * (k1 + 1.0)) / denom)
            raw_scores.append(score)

        if not raw_scores:
            return []
        # Bounded saturation avoids inflating a single incidental keyword match to 1.0
        return [s / (s + 1.8) if s > 0.0 else 0.0 for s in raw_scores]

    def search(
        self,
        query: str,
        department: str = "all",
        semester: str = "all",
        top_k: int = 4,
    ) -> list[tuple[DocumentChunk, float, int]]:
        """Run hybrid semantic + BM25 search scoped by department and semester.

        Returns tuples of (chunk, hybrid_score, exact_keyword_hits).
        """
        if not self._chunks:
            return []

        dept_filter = department.strip().upper() if department and department.lower() != "all" else None
        sem_filter = semester.strip().lower() if semester and semester.lower() != "all" else None

        candidate_indices = [
            idx
            for idx, c in enumerate(self._chunks)
            if (not dept_filter or c.department in (dept_filter, "GENERAL"))
            and (not sem_filter or c.semester in (sem_filter, "all"))
        ]
        if not candidate_indices:
            return []

        query_vec = self.embedder.embed_text(query)
        sem_sims = self._embeddings[candidate_indices] @ query_vec

        query_tokens = tokenize(query)
        bm25_norm = self._bm25_scores(query_tokens, candidate_indices)

        scored: list[tuple[DocumentChunk, float, int]] = []
        for pos, idx in enumerate(candidate_indices):
            chunk = self._chunks[idx]
            sem_score = float(max(0.0, sem_sims[pos]))
            kw_score = bm25_norm[pos]
            exact_hits = sum(1 for tok in set(query_tokens) if tok in self._doc_term_freqs[idx])
            hybrid = 0.55 * sem_score + 0.45 * kw_score
            scored.append((chunk, hybrid, exact_hits))

        scored.sort(key=lambda item: (item[1], item[2]), reverse=True)
        return scored[:top_k]


def _extract_grounded_sentences(question: str, chunks: Sequence[DocumentChunk]) -> str:
    """Synthesize a concise, strictly grounded answer from retrieved chunk sentences."""
    q_tokens = set(expand_tokens_with_synonyms(tokenize(question)))
    selected_lines: list[str] = []
    seen_snippets: set[str] = set()

    for chunk in chunks:
        raw_lines = [line.strip(" -*\t") for line in chunk.text.splitlines() if line.strip()]
        scored_lines: list[tuple[int, str]] = []
        for line in raw_lines:
            if line.startswith("#") or line.startswith("|---"):
                continue
            line_tokens = set(tokenize(line))
            overlap = len(q_tokens & line_tokens)
            if overlap > 0:
                scored_lines.append((overlap, line))

        scored_lines.sort(key=lambda pair: pair[0], reverse=True)
        chosen = scored_lines[:2] if scored_lines else [(0, raw_lines[0])] if raw_lines else []

        for _, line in chosen:
            normalized = line.lower()
            if normalized in seen_snippets:
                continue
            seen_snippets.add(normalized)
            selected_lines.append(f"{line} [{chunk.filename}, Page {chunk.page}]")
            if len(selected_lines) >= 4:
                break
        if len(selected_lines) >= 4:
            break

    if not selected_lines:
        top = chunks[0]
        excerpt = top.text[:260].strip()
        return f"{excerpt} [{top.filename}, Page {top.page}]"

    return "\n".join(f"- {item}" for item in selected_lines)


class RAGEngine:
    """Coordinates hybrid retrieval, grounding guardrails, and citation formatting."""

    def __init__(
        self,
        ingestion_service: IngestionService,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.ingestion_service = ingestion_service
        self.vector_store = HybridVectorStore(vector_store_dir=self.settings.vector_store_dir)
        self.refresh_index()

    def refresh_index(self) -> int:
        """Rebuild the vector store from all currently indexed chunks."""
        chunks = self.ingestion_service.get_all_chunks()
        self.vector_store.rebuild(chunks)
        return len(chunks)

    def answer_query(self, request: ChatQueryRequest) -> ChatQueryResponse:
        """Retrieve relevant chunks and produce a strictly grounded response with citations."""
        results = self.vector_store.search(
            query=request.question,
            department=request.department,
            semester=request.semester,
            top_k=request.top_k,
        )

        # Strict hallucination guardrail: require minimum hybrid score AND at least 1 exact token hit
        relevant = [
            (chunk, score, hits)
            for chunk, score, hits in results
            if score >= MIN_HYBRID_SCORE and hits >= 1
        ]

        if not relevant:
            return ChatQueryResponse(
                question=request.question,
                answer=(
                    "I could not find verified information for that query in the indexed college documents "
                    f"(Scope: {request.department} · Semester {request.semester}). "
                    "Try broadening your department/semester filters or upload the relevant document in the Knowledge Base Manager."
                ),
                grounded=False,
                confidence=0.0,
                department_scope=request.department,
                semester_scope=request.semester,
                citations=[],
            )

        top_score = relevant[0][1]
        # Keep only chunks reasonably close to the top hit so unrelated docs aren't cited
        filtered_chunks = [
            (chunk, score)
            for chunk, score, _ in relevant
            if score >= max(MIN_HYBRID_SCORE, top_score * 0.62)
        ]

        citations = [
            CitationItem(
                chunk_id=chunk.chunk_id,
                source=chunk.filename,
                page=chunk.page,
                department=chunk.department,
                category=chunk.category,
                semester=chunk.semester,
                score=round(min(score, 1.0), 3),
                snippet=chunk.text,
            )
            for chunk, score in filtered_chunks
        ]

        answer_text = _extract_grounded_sentences(
            request.question,
            [chunk for chunk, _ in filtered_chunks],
        )

        return ChatQueryResponse(
            question=request.question,
            answer=answer_text,
            grounded=True,
            confidence=round(min(top_score, 1.0), 3),
            department_scope=request.department,
            semester_scope=request.semester,
            citations=citations,
        )
