from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import get_current_user, require_roles
from app.core.permissions import KB_APPROVE_ROLES, KB_WRITE_ROLES
from app.database.connection import get_db
from app.schemas.knowledge import (
    AnswerCreate,
    AnswerOut,
    AnswerStatus,
    AnswerUpdate,
    AskOut,
    AskRequest,
    ChunkCreate,
    ChunkOut,
    MappingCreate,
    MappingOut,
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    SourceCreate,
    SourceOut,
)
from app.services import knowledge_service, retrieval_service

router = APIRouter(prefix="/knowledge", tags=["6. Knowledge Base (RAG)"])


# ---------- Questions ----------


@router.post("/questions", response_model=QuestionOut, status_code=201, summary="Create a canonical question")
def create_question(
    payload: QuestionCreate,
    user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.create_question(db, payload, user)


@router.get("/questions", response_model=list[QuestionOut], summary="List knowledge questions")
def list_questions(
    search: str | None = Query(default=None, description="Search question text"),
    only_active: bool = Query(default=False),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.list_questions(db, search, only_active)


@router.patch("/questions/{question_id}", response_model=QuestionOut, summary="Edit or deactivate a question")
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    _user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.update_question(db, question_id, payload)


# ---------- Answers ----------


@router.post("/answers", response_model=AnswerOut, status_code=201, summary="Create an answer (starts as DRAFT)")
def create_answer(
    payload: AnswerCreate,
    user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.create_answer(db, payload, user)


@router.get("/answers", response_model=list[AnswerOut], summary="List answers")
def list_answers(
    status_filter: AnswerStatus | None = Query(default=None, alias="status"),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.list_answers(db, status_filter)


@router.patch("/answers/{answer_id}", response_model=AnswerOut, summary="Edit an answer")
def update_answer(
    answer_id: int,
    payload: AnswerUpdate,
    _user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    """Editing an APPROVED answer sends it back to DRAFT for review."""
    return knowledge_service.update_answer(db, answer_id, payload)


@router.post("/answers/{answer_id}/approve", response_model=AnswerOut, summary="Approve an answer (Inventory Manager)")
def approve_answer(
    answer_id: int,
    user: dict[str, Any] = Depends(require_roles(*KB_APPROVE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.approve_answer(db, answer_id, user)


@router.post("/answers/{answer_id}/archive", response_model=AnswerOut, summary="Archive an answer (Inventory Manager)")
def archive_answer(
    answer_id: int,
    _user: dict[str, Any] = Depends(require_roles(*KB_APPROVE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.archive_answer(db, answer_id)


# ---------- Many-to-many mappings ----------


@router.post("/mappings", response_model=MappingOut, status_code=201, summary="Link a question to an answer")
def create_mapping(
    payload: MappingCreate,
    _user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    """One question can link to many answers; one answer can link to many questions."""
    return knowledge_service.create_mapping(db, payload)


@router.get("/mappings", summary="List question-answer mappings")
def list_mappings(
    question_id: int | None = Query(default=None),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.list_mappings(db, question_id)


@router.delete("/mappings", summary="Remove a question-answer link")
def delete_mapping(
    question_id: int = Query(...),
    answer_id: int = Query(...),
    _user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    knowledge_service.delete_mapping(db, question_id, answer_id)
    return {"message": "Mapping removed."}


# ---------- Sources and chunks ----------


@router.post("/sources", response_model=SourceOut, status_code=201, summary="Create a knowledge source (starts as DRAFT)")
def create_source(
    payload: SourceCreate,
    user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.create_source(db, payload, user)


@router.get("/sources", response_model=list[SourceOut], summary="List knowledge sources")
def list_sources(
    status_filter: AnswerStatus | None = Query(default=None, alias="status"),
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.list_sources(db, status_filter)


@router.post("/sources/{source_id}/approve", response_model=SourceOut, summary="Approve a source (Inventory Manager)")
def approve_source(
    source_id: int,
    user: dict[str, Any] = Depends(require_roles(*KB_APPROVE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.set_source_status(db, source_id, "APPROVED", user)


@router.post("/sources/{source_id}/archive", response_model=SourceOut, summary="Archive a source (Inventory Manager)")
def archive_source(
    source_id: int,
    user: dict[str, Any] = Depends(require_roles(*KB_APPROVE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.set_source_status(db, source_id, "ARCHIVED", user)


@router.get("/sources/{source_id}/chunks", response_model=list[ChunkOut], summary="List source text chunks")
def list_chunks(
    source_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    if not knowledge_service.fetch_source(db, source_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge source not found.")
    return knowledge_service.list_chunks(db, source_id)


@router.post(
    "/sources/{source_id}/chunks",
    response_model=ChunkOut,
    status_code=201,
    summary="Add a text chunk to a source",
)
def create_chunk(
    source_id: int,
    payload: ChunkCreate,
    _user: dict[str, Any] = Depends(require_roles(*KB_WRITE_ROLES)),
    db: psycopg.Connection = Depends(get_db),
):
    return knowledge_service.create_chunk(db, source_id, payload)


# ---------- Ask (RAG) ----------


@router.post("/ask", response_model=AskOut, summary="Ask a question (uses approved Knowledge Base only)")
def ask(
    payload: AskRequest,
    _user: dict[str, Any] = Depends(get_current_user),
    db: psycopg.Connection = Depends(get_db),
):
    """Retrieves approved answers and document chunks.

    If no reliable approved knowledge is found, the assistant says so.
    The LLM (Ollama) is optional; without it, the stored approved text is returned.
    """
    return retrieval_service.answer_question(db, payload.question)
