"""SQLite-backed chat session persistence and Markdown study brief exporter."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from src.services.rag_engine import CitationItem


class ChatMessageRecord(BaseModel):
    """Persisted chat turn with optional citations and grounding score."""

    id: int
    session_id: str
    role: str
    content: str
    grounded: bool
    confidence: float
    citations: list[CitationItem]
    created_at: str


class ChatSessionSummary(BaseModel):
    """Lightweight session entry shown in the dashboard sidebar."""

    id: str
    title: str
    department_scope: str
    semester_scope: str
    message_count: int
    created_at: str
    updated_at: str


class ChatSessionDetail(BaseModel):
    """Full session metadata and ordered message history."""

    id: str
    title: str
    department_scope: str
    semester_scope: str
    created_at: str
    updated_at: str
    messages: list[ChatMessageRecord]


class SQLiteChatStore:
    """Manages persistent chat sessions and messages in SQLite."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    department_scope TEXT NOT NULL DEFAULT 'all',
                    semester_scope TEXT NOT NULL DEFAULT 'all',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    grounded INTEGER NOT NULL DEFAULT 1,
                    confidence REAL NOT NULL DEFAULT 0.0,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                """
            )

    def create_session(
        self,
        title: str = "New Academic Session",
        department_scope: str = "all",
        semester_scope: str = "all",
    ) -> ChatSessionSummary:
        """Create and persist a new chat session."""
        session_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, title, department_scope, semester_scope, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, title.strip() or "New Academic Session", department_scope, semester_scope, now, now),
            )
        return ChatSessionSummary(
            id=session_id,
            title=title.strip() or "New Academic Session",
            department_scope=department_scope,
            semester_scope=semester_scope,
            message_count=0,
            created_at=now,
            updated_at=now,
        )

    def list_sessions(self, limit: int = 30) -> list[ChatSessionSummary]:
        """Return sessions ordered by most recently updated."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.title, s.department_scope, s.semester_scope, s.created_at, s.updated_at,
                       COUNT(m.id) AS message_count
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            ChatSessionSummary(
                id=row["id"],
                title=row["title"],
                department_scope=row["department_scope"],
                semester_scope=row["semester_scope"],
                message_count=int(row["message_count"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def get_session(self, session_id: str) -> ChatSessionDetail | None:
        """Fetch a session and its chronological message history."""
        with self._connect() as conn:
            s_row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if s_row is None:
                return None

            m_rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()

        messages = [
            ChatMessageRecord(
                id=int(r["id"]),
                session_id=r["session_id"],
                role=r["role"],
                content=r["content"],
                grounded=bool(r["grounded"]),
                confidence=float(r["confidence"]),
                citations=[CitationItem(**c) for c in json.loads(r["citations_json"] or "[]")],
                created_at=r["created_at"],
            )
            for r in m_rows
        ]
        return ChatSessionDetail(
            id=s_row["id"],
            title=s_row["title"],
            department_scope=s_row["department_scope"],
            semester_scope=s_row["semester_scope"],
            created_at=s_row["created_at"],
            updated_at=s_row["updated_at"],
            messages=messages,
        )

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        grounded: bool = True,
        confidence: float = 0.0,
        citations: list[CitationItem] | None = None,
        department_scope: str | None = None,
        semester_scope: str | None = None,
    ) -> ChatMessageRecord:
        """Append a message to a session and auto-title from the first user query."""
        now = datetime.now(timezone.utc).isoformat()
        citations_list = citations or []
        citations_json = json.dumps([c.model_dump() for c in citations_list])

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO messages (session_id, role, content, grounded, confidence, citations_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, role, content, int(grounded), float(confidence), citations_json, now),
            )
            msg_id = int(cur.lastrowid)

            if role == "user":
                s_row = conn.execute("SELECT title FROM sessions WHERE id = ?", (session_id,)).fetchone()
                if s_row and s_row["title"] == "New Academic Session":
                    short_title = content.strip().replace("\n", " ")[:54]
                    if len(content.strip()) > 54:
                        short_title += "..."
                    conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (short_title, session_id))

            conn.execute(
                """
                UPDATE sessions
                SET updated_at = ?,
                    department_scope = COALESCE(?, department_scope),
                    semester_scope = COALESCE(?, semester_scope)
                WHERE id = ?
                """,
                (now, department_scope, semester_scope, session_id),
            )

        return ChatMessageRecord(
            id=msg_id,
            session_id=session_id,
            role=role,
            content=content,
            grounded=grounded,
            confidence=confidence,
            citations=citations_list,
            created_at=now,
        )

    def delete_session(self, session_id: str) -> bool:
        """Delete a single chat session and its messages."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def clear_all_sessions(self) -> int:
        """Delete all persisted chat sessions and return deleted count."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM sessions")
            return cur.rowcount

    def export_study_brief_markdown(self, session_id: str) -> str | None:
        """Format a session's Q&A conversation and cited excerpts as a Markdown Study Brief."""
        session = self.get_session(session_id)
        if session is None:
            return None

        lines: list[str] = [
            f"# Study Brief: {session.title}",
            "",
            f"- **Session ID**: `{session.id}`",
            f"- **Scope**: Department `{session.department_scope}` | Semester `{session.semester_scope}`",
            f"- **Generated (UTC)**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            "",
            "---",
            "",
            "## Q&A Transcript",
            "",
        ]

        collected_citations: dict[str, CitationItem] = {}
        for msg in session.messages:
            if msg.role == "user":
                lines.append(f"### Question")
                lines.append(msg.content)
                lines.append("")
            else:
                badge = (
                    f"Grounded ({round(msg.confidence * 100)}% match)"
                    if msg.grounded
                    else "Unverified / Guardrail"
                )
                lines.append(f"**Assistant — {badge}**")
                lines.append("")
                lines.append(msg.content)
                lines.append("")
                for cit in msg.citations:
                    collected_citations[cit.chunk_id] = cit

        if collected_citations:
            lines.append("---")
            lines.append("")
            lines.append("## Cited Sources & Verified Excerpts")
            lines.append("")
            for cit in collected_citations.values():
                lines.append(
                    f"### [{cit.source}, Page {cit.page}] ({cit.department} · Sem {cit.semester})"
                )
                lines.append(f"> {cit.snippet}")
                lines.append("")

        return "\n".join(lines).strip() + "\n"
