"""Knowledge retrieval for the /knowledge/ask endpoint.

Current retrieval is lexical (token matching) over:
  1. active questions linked to APPROVED answers through the many-to-many mapping
  2. active chunks from APPROVED knowledge sources

pgvector semantic search is prepared in the schema (knowledge_chunks.embedding)
but is not active until an embedding model is selected. The language model
(Ollama) is optional: when it is disabled or offline, the stored approved
answer text is returned unchanged.
"""

import re
from typing import Any

import psycopg

from app.agents import ollama_client

STOP_WORDS = {
    # English
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "should",
    "that", "the", "this", "to", "we", "what", "when", "where", "which", "who",
    "why", "will", "with", "you", "your", "much", "many", "there", "if", "have",
    # Bengali common words
    "কি", "কী", "কিভাবে", "কীভাবে", "আমি", "আমার", "এর", "এই", "ও", "এবং", "করে",
    "করা", "করব", "হয়", "হবে", "কোথায়", "কত", "টা", "টি", "থেকে", "জন্য", "একটা",
}

QUESTION_MATCH_THRESHOLD = 0.6
CHUNK_MATCH_THRESHOLD = 0.2
MAX_ANSWERS = 5
MAX_CHUNKS = 3


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s\u0980-\u09FF]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> set[str]:
    return {t for t in normalize(text).split() if len(t) > 1 and t not in STOP_WORDS}


def question_score(query_norm: str, query_tokens: set[str], stored_question: str) -> float:
    stored_norm = normalize(stored_question)
    if not stored_norm:
        return 0.0
    if query_norm == stored_norm:
        return 1.0
    if stored_norm in query_norm or query_norm in stored_norm:
        return 0.95
    stored_tokens = tokenize(stored_question)
    if len(stored_tokens) < 2 or not query_tokens:
        return 0.0
    overlap = len(query_tokens & stored_tokens)
    if overlap < 2 and overlap < len(stored_tokens):
        # One shared word is not enough unless the stored question has only one keyword.
        if overlap == 0 or len(stored_tokens) > 1:
            return 0.0
    coverage = overlap / len(stored_tokens)
    precision = overlap / len(query_tokens)
    return round(0.7 * coverage + 0.3 * precision, 4)


def chunk_score(query_tokens: set[str], chunk_text: str) -> float:
    if not query_tokens:
        return 0.0
    chunk_tokens = tokenize(chunk_text)
    if not chunk_tokens:
        return 0.0
    overlap = len(query_tokens & chunk_tokens)
    if overlap == 0:
        return 0.0
    return round(overlap / len(query_tokens), 4)


def retrieve_answers(
    db: psycopg.Connection, query_norm: str, query_tokens: set[str]
) -> tuple[list[str], list[dict[str, Any]]]:
    questions = db.execute(
        """
        SELECT question_id, question_text
        FROM knowledge_questions
        WHERE is_active = TRUE
        """
    ).fetchall()

    scored = []
    for q in questions:
        score = question_score(query_norm, query_tokens, q["question_text"])
        if score >= QUESTION_MATCH_THRESHOLD:
            scored.append((score, q))
    scored.sort(key=lambda item: (-item[0], item[1]["question_id"]))
    matched = scored[:3]
    matched_questions = [q["question_text"] for _, q in matched]

    if not matched:
        return matched_questions, []

    question_ids = [q["question_id"] for _, q in matched]
    rows = db.execute(
        """
        SELECT
            a.answer_id,
            a.answer_text,
            a.answer_type,
            a.source_id,
            s.source_title,
            m.priority,
            m.question_id,
            q.question_text AS matched_question
        FROM question_answer_mapping m
        JOIN knowledge_answers a ON a.answer_id = m.answer_id
        JOIN knowledge_questions q ON q.question_id = m.question_id
        LEFT JOIN knowledge_sources s ON s.source_id = a.source_id
        WHERE m.question_id = ANY(%s)
          AND a.status = 'APPROVED'
          AND (a.source_id IS NULL OR s.status = 'APPROVED')
        ORDER BY m.priority DESC, a.answer_id ASC
        """,
        (question_ids,),
    ).fetchall()

    answers: list[dict[str, Any]] = []
    seen: set[int] = set()
    for row in rows:
        if row["answer_id"] in seen:
            continue
        seen.add(row["answer_id"])
        answers.append(row)
        if len(answers) >= MAX_ANSWERS:
            break
    return matched_questions, answers


def retrieve_chunks(
    db: psycopg.Connection, query_tokens: set[str]
) -> list[dict[str, Any]]:
    rows = db.execute(
        """
        SELECT
            c.chunk_id,
            c.source_id,
            s.source_title,
            c.chunk_number,
            c.chunk_text,
            c.page_number
        FROM knowledge_chunks c
        JOIN knowledge_sources s ON s.source_id = c.source_id
        WHERE c.is_active = TRUE
          AND s.status = 'APPROVED'
          AND c.embedding IS NULL
        """
    ).fetchall()

    scored = []
    for row in rows:
        score = chunk_score(query_tokens, row["chunk_text"])
        if score >= CHUNK_MATCH_THRESHOLD:
            scored.append({**row, "score": score})
    scored.sort(key=lambda item: (-item["score"], item["chunk_id"]))
    return scored[:MAX_CHUNKS]


def build_prompt(question: str, answers: list[dict[str, Any]], chunks: list[dict[str, Any]]) -> str:
    context_parts: list[str] = []
    for idx, answer in enumerate(answers, start=1):
        source = answer.get("source_title") or "no source document"
        context_parts.append(f"[Answer {idx} | source: {source}]\n{answer['answer_text']}")
    for chunk in chunks:
        page = f", page {chunk['page_number']}" if chunk.get("page_number") else ""
        context_parts.append(
            f"[Document: {chunk['source_title']}{page}]\n{chunk['chunk_text']}"
        )
    context = "\n\n".join(context_parts)
    return (
        "You are the inventory assistant of a small woven pants factory. "
        "Answer ONLY from the approved context below. If the context does not contain "
        "the answer, say that the approved knowledge base has no answer. "
        "Do not invent policies. Keep the answer short and clear.\n\n"
        f"Question: {question}\n\n"
        f"Approved context:\n{context}\n\n"
        "Answer:"
    )


def answer_question(db: psycopg.Connection, question: str) -> dict[str, Any]:
    query_norm = normalize(question)
    query_tokens = tokenize(question)

    matched_questions, answers = retrieve_answers(db, query_norm, query_tokens)
    chunks = retrieve_chunks(db, query_tokens)

    note = (
        "Retrieval used approved question-answer mappings and approved document chunks "
        "(keyword matching). Semantic pgvector search is not active until an embedding model is chosen."
    )

    if not answers and not chunks:
        return {
            "question": question,
            "answer": "The approved knowledge base has no reliable answer for this question.",
            "used_llm": False,
            "reliable": False,
            "matched_questions": matched_questions,
            "answers": [],
            "chunks": [],
            "note": note,
        }

    base_answer = answers[0]["answer_text"] if answers else chunks[0]["chunk_text"]

    used_llm = False
    final_answer = base_answer
    llm_text = ollama_client.generate(
        build_prompt(question, answers, chunks),
        system="You answer from approved factory knowledge only. Never invent policy.",
    )
    if llm_text:
        final_answer = llm_text.strip()
        used_llm = True
    else:
        note += " Ollama is disabled or unavailable, so the stored approved answer is shown."

    return {
        "question": question,
        "answer": final_answer,
        "used_llm": used_llm,
        "reliable": True,
        "matched_questions": matched_questions,
        "answers": [
            {
                "answer_id": a["answer_id"],
                "answer_text": a["answer_text"],
                "answer_type": a["answer_type"],
                "source_id": a["source_id"],
                "source_title": a["source_title"],
                "priority": a["priority"],
                "matched_question": a["matched_question"],
            }
            for a in answers
        ],
        "chunks": [
            {
                "chunk_id": c["chunk_id"],
                "source_id": c["source_id"],
                "source_title": c["source_title"],
                "chunk_number": c["chunk_number"],
                "chunk_text": c["chunk_text"],
                "page_number": c["page_number"],
                "score": c["score"],
            }
            for c in chunks
        ],
        "note": note,
    }
