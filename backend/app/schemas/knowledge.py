from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AnswerType = Literal["SHORT_ANSWER", "PROCEDURE", "POLICY", "EXPLANATION"]
AnswerStatus = Literal["DRAFT", "APPROVED", "ARCHIVED"]
SourceType = Literal["SOP", "POLICY", "MANUAL", "FAQ", "OTHER"]
SourceStatus = Literal["DRAFT", "APPROVED", "ARCHIVED"]


class QuestionCreate(BaseModel):
    question_text: str = Field(min_length=3, max_length=500)
    language_code: str = Field(default="en", min_length=2, max_length=10)


class QuestionUpdate(BaseModel):
    question_text: str | None = Field(default=None, min_length=3, max_length=500)
    language_code: str | None = Field(default=None, min_length=2, max_length=10)
    is_active: bool | None = None


class QuestionOut(BaseModel):
    question_id: int
    question_text: str
    language_code: str
    is_active: bool
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime


class SourceCreate(BaseModel):
    source_title: str = Field(min_length=2, max_length=200)
    source_type: SourceType = "SOP"
    file_name: str | None = Field(default=None, max_length=255)
    source_reference: str | None = None


class SourceOut(BaseModel):
    source_id: int
    source_title: str
    source_type: SourceType
    file_name: str | None = None
    source_reference: str | None = None
    status: SourceStatus
    uploaded_by: int | None = None
    approved_by: int | None = None
    approved_at: datetime | None = None
    created_at: datetime


class ChunkCreate(BaseModel):
    chunk_text: str = Field(min_length=3)
    chunk_number: int | None = Field(default=None, ge=0)
    page_number: int | None = Field(default=None, ge=0)
    metadata: dict = Field(default_factory=dict)


class ChunkOut(BaseModel):
    chunk_id: int
    source_id: int
    chunk_number: int
    chunk_text: str
    page_number: int | None = None
    metadata: dict
    is_active: bool
    created_at: datetime
    has_embedding: bool = False


class AnswerCreate(BaseModel):
    answer_text: str = Field(min_length=3)
    answer_type: AnswerType = "SHORT_ANSWER"
    source_id: int | None = Field(default=None, gt=0)


class AnswerUpdate(BaseModel):
    answer_text: str | None = Field(default=None, min_length=3)
    answer_type: AnswerType | None = None
    source_id: int | None = Field(default=None, gt=0)


class AnswerOut(BaseModel):
    answer_id: int
    answer_text: str
    answer_type: AnswerType
    source_id: int | None = None
    source_title: str | None = None
    status: AnswerStatus
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime
    approved_by: int | None = None
    approved_at: datetime | None = None


class MappingCreate(BaseModel):
    question_id: int = Field(gt=0)
    answer_id: int = Field(gt=0)
    relevance_note: str | None = Field(default=None, max_length=300)
    priority: int = Field(default=0, ge=0)


class MappingOut(BaseModel):
    question_id: int
    answer_id: int
    relevance_note: str | None = None
    priority: int


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class AskAnswerOut(BaseModel):
    answer_id: int
    answer_text: str
    answer_type: AnswerType
    source_id: int | None = None
    source_title: str | None = None
    priority: int
    matched_question: str


class AskChunkOut(BaseModel):
    chunk_id: int
    source_id: int
    source_title: str
    chunk_number: int
    chunk_text: str
    page_number: int | None = None
    score: float


class AskOut(BaseModel):
    question: str
    answer: str
    used_llm: bool
    reliable: bool
    matched_questions: list[str]
    answers: list[AskAnswerOut]
    chunks: list[AskChunkOut]
    note: str
