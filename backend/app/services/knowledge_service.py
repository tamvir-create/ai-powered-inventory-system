"""Knowledge Base CRUD and approval rules.

Questions, answers and mappings form a many-to-many relation:
one question can link to many answers, one answer can link to many questions.
Only APPROVED, active content is used for retrieval.
"""

from typing import Any

import psycopg
from fastapi import HTTPException, status
from psycopg.types.json import Jsonb

from app.core import permissions as perm
from app.schemas.knowledge import (
    AnswerCreate,
    AnswerUpdate,
    ChunkCreate,
    MappingCreate,
    QuestionCreate,
    QuestionUpdate,
    SourceCreate,
)

QUESTION_COLS = """
    question_id, question_text, language_code, is_active, created_by, created_at, updated_at
"""

SOURCE_COLS = """
    source_id, source_title, source_type, file_name, source_reference, status,
    uploaded_by, approved_by, approved_at, created_at
"""

ANSWER_SELECT = """
SELECT
    a.answer_id,
    a.answer_text,
    a.answer_type,
    a.source_id,
    s.source_title,
    a.status,
    a.created_by,
    a.created_at,
    a.updated_at,
    a.approved_by,
    a.approved_at
FROM knowledge_answers a
LEFT JOIN knowledge_sources s ON s.source_id = a.source_id
"""

CHUNK_SELECT = """
SELECT
    chunk_id, source_id, chunk_number, chunk_text, page_number, metadata, is_active, created_at,
    (embedding IS NOT NULL) AS has_embedding
FROM knowledge_chunks
"""


def _not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _unique_conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


# ---------- Sources ----------


def create_source(
    db: psycopg.Connection, payload: SourceCreate, user: dict[str, Any]
) -> dict[str, Any]:
    row = db.execute(
        """
        INSERT INTO knowledge_sources (source_title, source_type, file_name, source_reference, uploaded_by)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING source_id
        """,
        (
            payload.source_title,
            payload.source_type,
            payload.file_name,
            payload.source_reference,
            user["user_id"],
        ),
    ).fetchone()
    return fetch_source(db, row["source_id"])


def fetch_source(db: psycopg.Connection, source_id: int) -> dict[str, Any] | None:
    return db.execute(
        f"SELECT {SOURCE_COLS} FROM knowledge_sources WHERE source_id = %s", (source_id,)
    ).fetchone()


def list_sources(db: psycopg.Connection, status_filter: str | None = None) -> list[dict[str, Any]]:
    query = f"SELECT {SOURCE_COLS} FROM knowledge_sources WHERE TRUE"
    params: list[Any] = []
    if status_filter:
        query += " AND status = %s"
        params.append(status_filter)
    query += " ORDER BY source_id"
    return db.execute(query, params).fetchall()


def set_source_status(
    db: psycopg.Connection, source_id: int, new_status: str, user: dict[str, Any]
) -> dict[str, Any]:
    if new_status not in ("APPROVED", "ARCHIVED"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Source status can only be set to APPROVED or ARCHIVED.",
        )
    if not fetch_source(db, source_id):
        raise _not_found("Knowledge source not found.")
    if new_status == "APPROVED":
        db.execute(
            "UPDATE knowledge_sources SET status = 'APPROVED', approved_by = %s, approved_at = NOW() WHERE source_id = %s",
            (user["user_id"], source_id),
        )
    else:
        db.execute(
            "UPDATE knowledge_sources SET status = 'ARCHIVED' WHERE source_id = %s", (source_id,)
        )
    return fetch_source(db, source_id)


# ---------- Chunks ----------


def fetch_chunk(db: psycopg.Connection, chunk_id: int) -> dict[str, Any] | None:
    return db.execute(CHUNK_SELECT + " WHERE chunk_id = %s", (chunk_id,)).fetchone()


def list_chunks(db: psycopg.Connection, source_id: int) -> list[dict[str, Any]]:
    return db.execute(
        CHUNK_SELECT + " WHERE source_id = %s ORDER BY chunk_number", (source_id,)
    ).fetchall()


def create_chunk(
    db: psycopg.Connection, source_id: int, payload: ChunkCreate
) -> dict[str, Any]:
    if not fetch_source(db, source_id):
        raise _not_found("Knowledge source not found.")

    chunk_number = payload.chunk_number
    if chunk_number is None:
        row = db.execute(
            "SELECT COALESCE(MAX(chunk_number) + 1, 0) AS next_number FROM knowledge_chunks WHERE source_id = %s",
            (source_id,),
        ).fetchone()
        chunk_number = row["next_number"]

    try:
        row = db.execute(
            """
            INSERT INTO knowledge_chunks (source_id, chunk_number, chunk_text, page_number, metadata)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING chunk_id
            """,
            (source_id, chunk_number, payload.chunk_text, payload.page_number, Jsonb(payload.metadata)),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise _unique_conflict(f"Chunk number {chunk_number} already exists for this source.")
    return fetch_chunk(db, row["chunk_id"])


# ---------- Questions ----------


def create_question(
    db: psycopg.Connection, payload: QuestionCreate, user: dict[str, Any]
) -> dict[str, Any]:
    try:
        row = db.execute(
            """
            INSERT INTO knowledge_questions (question_text, language_code, created_by)
            VALUES (%s, %s, %s)
            RETURNING question_id
            """,
            (payload.question_text.strip(), payload.language_code, user["user_id"]),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise _unique_conflict("This question already exists for this language.")
    return fetch_question(db, row["question_id"])


def fetch_question(db: psycopg.Connection, question_id: int) -> dict[str, Any] | None:
    return db.execute(
        f"SELECT {QUESTION_COLS} FROM knowledge_questions WHERE question_id = %s", (question_id,)
    ).fetchone()


def list_questions(
    db: psycopg.Connection, search: str | None = None, only_active: bool = False
) -> list[dict[str, Any]]:
    query = f"SELECT {QUESTION_COLS} FROM knowledge_questions WHERE TRUE"
    params: list[Any] = []
    if only_active:
        query += " AND is_active = TRUE"
    if search:
        query += " AND question_text ILIKE %s"
        params.append(f"%{search}%")
    query += " ORDER BY question_id"
    return db.execute(query, params).fetchall()


def update_question(
    db: psycopg.Connection, question_id: int, payload: QuestionUpdate
) -> dict[str, Any]:
    if not fetch_question(db, question_id):
        raise _not_found("Question not found.")
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return fetch_question(db, question_id)
    sets: list[str] = []
    params: list[Any] = []
    for field in ("question_text", "language_code", "is_active"):
        if field in data and data[field] is not None:
            sets.append(f"{field} = %s")
            params.append(data[field].strip() if field == "question_text" else data[field])
    if sets:
        params.append(question_id)
        try:
            db.execute(
                f"UPDATE knowledge_questions SET {', '.join(sets)} WHERE question_id = %s",
                params,
            )
        except psycopg.errors.UniqueViolation:
            raise _unique_conflict("This question already exists for this language.")
    return fetch_question(db, question_id)


# ---------- Answers ----------


def fetch_answer(db: psycopg.Connection, answer_id: int) -> dict[str, Any] | None:
    return db.execute(ANSWER_SELECT + " WHERE a.answer_id = %s", (answer_id,)).fetchone()


def list_answers(
    db: psycopg.Connection, status_filter: str | None = None
) -> list[dict[str, Any]]:
    query = ANSWER_SELECT + " WHERE TRUE"
    params: list[Any] = []
    if status_filter:
        query += " AND a.status = %s"
        params.append(status_filter)
    query += " ORDER BY a.answer_id"
    return db.execute(query, params).fetchall()


def _check_source(db: psycopg.Connection, source_id: int | None) -> None:
    if source_id is not None and not fetch_source(db, source_id):
        raise _not_found("Knowledge source not found.")


def create_answer(
    db: psycopg.Connection, payload: AnswerCreate, user: dict[str, Any]
) -> dict[str, Any]:
    _check_source(db, payload.source_id)
    row = db.execute(
        """
        INSERT INTO knowledge_answers (answer_text, answer_type, source_id, created_by)
        VALUES (%s, %s, %s, %s)
        RETURNING answer_id
        """,
        (payload.answer_text.strip(), payload.answer_type, payload.source_id, user["user_id"]),
    ).fetchone()
    return fetch_answer(db, row["answer_id"])


def update_answer(
    db: psycopg.Connection, answer_id: int, payload: AnswerUpdate
) -> dict[str, Any]:
    current = fetch_answer(db, answer_id)
    if not current:
        raise _not_found("Answer not found.")
    if current["status"] == "ARCHIVED":
        raise _unique_conflict("An archived answer cannot be edited. Create a new answer instead.")

    data = payload.model_dump(exclude_unset=True)
    sets: list[str] = []
    params: list[Any] = []
    if "answer_text" in data and data["answer_text"] is not None:
        sets.append("answer_text = %s")
        params.append(data["answer_text"].strip())
    if "answer_type" in data and data["answer_type"] is not None:
        sets.append("answer_type = %s")
        params.append(data["answer_type"])
    if "source_id" in data:
        _check_source(db, data["source_id"])
        sets.append("source_id = %s")
        params.append(data["source_id"])

    if not sets:
        return current

    # Editing an approved answer sends it back for approval review.
    if current["status"] == "APPROVED":
        sets.extend(["status = 'DRAFT'", "approved_by = NULL", "approved_at = NULL"])

    params.append(answer_id)
    db.execute(f"UPDATE knowledge_answers SET {', '.join(sets)} WHERE answer_id = %s", params)
    return fetch_answer(db, answer_id)


def approve_answer(
    db: psycopg.Connection, answer_id: int, user: dict[str, Any]
) -> dict[str, Any]:
    current = fetch_answer(db, answer_id)
    if not current:
        raise _not_found("Answer not found.")
    if current["status"] == "ARCHIVED":
        raise _unique_conflict("An archived answer cannot be approved.")
    db.execute(
        "UPDATE knowledge_answers SET status = 'APPROVED', approved_by = %s, approved_at = NOW() WHERE answer_id = %s",
        (user["user_id"], answer_id),
    )
    return fetch_answer(db, answer_id)


def archive_answer(db: psycopg.Connection, answer_id: int) -> dict[str, Any]:
    if not fetch_answer(db, answer_id):
        raise _not_found("Answer not found.")
    db.execute("UPDATE knowledge_answers SET status = 'ARCHIVED' WHERE answer_id = %s", (answer_id,))
    return fetch_answer(db, answer_id)


# ---------- Many-to-many mappings ----------


def create_mapping(db: psycopg.Connection, payload: MappingCreate) -> dict[str, Any]:
    if not fetch_question(db, payload.question_id):
        raise _not_found("Question not found.")
    if not fetch_answer(db, payload.answer_id):
        raise _not_found("Answer not found.")
    try:
        db.execute(
            """
            INSERT INTO question_answer_mapping (question_id, answer_id, relevance_note, priority)
            VALUES (%s, %s, %s, %s)
            """,
            (payload.question_id, payload.answer_id, payload.relevance_note, payload.priority),
        )
    except psycopg.errors.UniqueViolation:
        raise _unique_conflict("This question is already linked to this answer.")
    return {
        "question_id": payload.question_id,
        "answer_id": payload.answer_id,
        "relevance_note": payload.relevance_note,
        "priority": payload.priority,
    }


def delete_mapping(db: psycopg.Connection, question_id: int, answer_id: int) -> None:
    row = db.execute(
        """
        DELETE FROM question_answer_mapping
        WHERE question_id = %s AND answer_id = %s
        RETURNING question_id
        """,
        (question_id, answer_id),
    ).fetchone()
    if not row:
        raise _not_found("Mapping not found.")


def list_mappings(db: psycopg.Connection, question_id: int | None = None) -> list[dict[str, Any]]:
    query = """
    SELECT
        m.question_id, q.question_text, m.answer_id, m.relevance_note, m.priority,
        a.answer_text, a.status AS answer_status
    FROM question_answer_mapping m
    JOIN knowledge_questions q ON q.question_id = m.question_id
    JOIN knowledge_answers a ON a.answer_id = m.answer_id
    WHERE TRUE
    """
    params: list[Any] = []
    if question_id:
        query += " AND m.question_id = %s"
        params.append(question_id)
    query += " ORDER BY m.question_id, m.priority DESC, m.answer_id"
    return db.execute(query, params).fetchall()


def is_kb_writer(user: dict[str, Any]) -> bool:
    return user["role"] in perm.KB_WRITE_ROLES
