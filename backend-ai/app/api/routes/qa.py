import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.llm import OllamaClientError
from app.rag import answer_question
from app.rag.orchestrator import answer_question_stream
from app.rag.entity_resolver import build_entity_resolution_terms
from app.rag.graph_retriever import build_graph_context
from app.rag.index_store import get_index_stats, load_all_chunks
from app.rag.retriever import retrieve_top_chunks

router = APIRouter()


class QaResponse(BaseModel):
    answer: str
    sources: list = Field(default_factory=list)
    knowledge_path: list = Field(default_factory=list)
    normalization: list = Field(default_factory=list)


@router.post("/qa", response_model=QaResponse)
async def qa(request: Request):
    question, mode, history, _session_id = await _read_qa_request(request)
    try:
        payload = answer_question(question, mode=mode, history=history)
    except OllamaClientError as exc:
        raise HTTPException(status_code=502, detail={"error": str(exc)}) from exc
    return QaResponse(**payload)


@router.post("/qa/stream")
async def qa_stream(request: Request):
    """Streaming endpoint — multi-turn via client-supplied history."""
    question, mode, history, _session_id = await _read_qa_request(request)

    def event_generator():
        try:
            for event in answer_question_stream(question, mode=mode, history=history):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except OllamaClientError as exc:
            yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/qa/debug")
async def qa_debug(request: Request):
    question, _mode, _history = await _read_qa_request(request)
    chunks = load_all_chunks()
    graph_context = build_graph_context(question)
    entity_names = build_entity_resolution_terms(graph_context.get("resolved_entities") or [])
    for item in graph_context.get("entities") or []:
        value = str(item.get("name") or "").strip()
        if value and value not in entity_names:
            entity_names.append(value)
    base_matches = retrieve_top_chunks(
        question,
        chunks,
        top_k=settings.qa_retrieval_top_k * 2,
        entity_terms=entity_names,
    )
    base_matches.sort(key=lambda x: float(x.get("score", 0)), reverse=True)
    matches = base_matches[: max(1, settings.qa_retrieval_top_k)]
    return {
        "query": question,
        "top_k": settings.qa_retrieval_top_k,
        "index": get_index_stats(),
        "query_entities": graph_context.get("query_entities") or [],
        "entity_resolution": graph_context.get("resolved_entities") or [],
        "graph_entity_resolution": [
            {
                "query": item.get("original_name") or item.get("name") or "",
                "resolved": item.get("name") or "",
                "match_source": item.get("match_source") or "canonical",
            }
            for item in graph_context.get("entities") or []
            if item.get("original_name") or item.get("match_source") == "alias"
        ],
        "graph_relation_resolution": [
            {
                "query": item.get("original_type") or item.get("type") or "",
                "resolved": item.get("type") or "",
                "match_source": item.get("type_match_source") or "canonical",
            }
            for item in graph_context.get("relations") or []
            if item.get("original_type") or item.get("type_match_source") == "alias"
        ],
        "graph_entities": graph_context.get("entities") or [],
        "graph_relations": graph_context.get("relations") or [],
        "matches": [
            {
                "doc_id": item.get("doc_id"),
                "chunk_id": item.get("chunk_id"),
                "parent_id": item.get("parent_id"),
                "section_title": item.get("section_title"),
                "page": item.get("page"),
                "score": round(float(item.get("score", 0.0)), 4),
                "lexical_score": round(float(item.get("lexical_score", 0.0)), 4),
                "vector_score": round(float(item.get("vector_score", 0.0)), 4),
                "entity_score": round(float(item.get("entity_score", 0.0)), 4),
                "graph_score": round(float(item.get("graph_score", 0.0)), 4),
                "resolved_entities": item.get("resolved_entities") or [],
                "entity_filter_pass": bool(item.get("entity_filter_pass", True)),
                "raw_vector_score": round(float(item.get("raw_vector_score", 0.0)), 4),
                "matched_terms": item.get("matched_terms") or {},
                "text_preview": str(item.get("text") or "").strip()[:300],
                "context_preview": str(item.get("context_text") or "").strip()[:320],
            }
            for item in matches
        ],
    }


async def _read_question(request: Request) -> str:
    question, _mode, _history = await _read_qa_request(request)
    return question


async def _read_qa_request(request: Request) -> tuple[str, str | None, list[dict], str]:
    body_bytes = await request.body()
    if not body_bytes:
        raise HTTPException(status_code=400, detail={"error": "empty body"})
    try:
        data = json.loads(body_bytes.decode("utf-8", errors="replace"))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": "invalid json"})
    question = data.get("question") or data.get("query") or data.get("message") or data.get("msg")
    question = str(question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail={"error": "question is required"})
    mode = str(data.get("mode") or data.get("qa_mode") or data.get("type") or "").strip() or None
    history = _clean_history(data.get("history"))
    session_id = str(data.get("sessionId") or data.get("session_id") or "").strip()
    return question, mode, history, session_id




def _clean_history(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    cleaned: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role not in ("user", "assistant"):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        cleaned.append({"role": role, "content": content})
    return cleaned[-10:]  # keep last 10 turns max
