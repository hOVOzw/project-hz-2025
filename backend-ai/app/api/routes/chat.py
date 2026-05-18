"""会话式多轮对话接口，集成意图路由、社区检索和结构化上下文构建。"""

import json
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.llm import OllamaClientError
from app.rag.answer_generator import generate_answer, generate_answer_stream
from app.rag.community_retriever import retrieve_communities
from app.rag.context_builder import build_context
from app.rag.conversation_memory import load_session, recent_history, save_turn
from app.rag.entity_resolver import extract_query_entities
from app.rag.evidence_fusion import fuse_evidence
from app.rag.graph_retriever import build_graph_context
from app.rag.index_store import load_all_chunks
from app.rag.intent_router import Intent, intent_weights, retrievers_for_intent, route_intent
from app.rag.query_rewriter import needs_rewrite, rewrite_query

router = APIRouter()

# Global orchestrator (initialized lazily)
_orchestrator = None


def _get_orchestrator():
    global _orchestrator
    if _orchestrator is None:
        from app.rag.retrieval_orchestrator import RetrievalOrchestrator
        chunks = load_all_chunks()
        _orchestrator = RetrievalOrchestrator(chunks)
    return _orchestrator


# ── POST /ai/chat ──

@router.post("/chat")
async def chat(request: Request):
    body = await _read_body(request)
    session_id = body.get("session_id") or str(uuid.uuid4())
    message = body.get("message", "").strip()
    if not message:
        raise HTTPException(status_code=400, detail={"error": "message is required"})

    result = await _process_chat(session_id, message, stream=False)
    return result


# ── POST /ai/chat/stream ──

@router.post("/chat/stream")
async def chat_stream(request: Request):
    body = await _read_body(request)
    session_id = body.get("session_id") or str(uuid.uuid4())
    message = body.get("message", "").strip()
    if not message:
        raise HTTPException(status_code=400, detail={"error": "message is required"})

    def event_generator():
        try:
            for event in _process_chat_stream(session_id, message):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except OllamaClientError as exc:
            yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ── Core processing ──

async def _process_chat(session_id: str, message: str, stream: bool = False) -> Dict[str, Any]:
    """Full chat pipeline: rewrite → intent → retrieve → fuse → answer → save."""
    # 1. Load history
    history_turns = recent_history(session_id, turns=5)
    history = [
        {"role": "user", "content": t["user_message"]}
        for t in history_turns
    ] + [
        {"role": "assistant", "content": t["assistant_answer"]}
        for t in history_turns
    ]
    # Interleave: user → assistant pairs
    history_pairs: list[dict] = []
    for t in history_turns:
        history_pairs.append({"role": "user", "content": t["user_message"]})
        if t.get("assistant_answer"):
            history_pairs.append({"role": "assistant", "content": t["assistant_answer"]})

    # 2. Rewrite
    if needs_rewrite(message, history_pairs):
        rewritten = rewrite_query(message, history_pairs)
    else:
        rewritten = message

    # 3. Intent routing
    intent_result = route_intent(message)
    intent = intent_result.intent

    # 4. No retrieval path
    if intent == Intent.NO_RETRIEVAL:
        answer = generate_answer(f"用户说: {message}\n请友好地简短回复。")
        save_turn(
            session_id,
            user_message=message,
            rewritten_query=rewritten,
            assistant_answer=answer,
        )
        return {
            "answer": answer,
            "rewritten_query": rewritten,
            "intent_type": intent,
            "retrieved_sources": [],
            "retrieved_entities": [],
            "retrieved_relations": [],
            "retrieved_communities": [],
            "need_retrieval": False,
            "session_id": session_id,
        }

    # 5. Multi-channel retrieval
    orch = _get_orchestrator()
    entity_terms = extract_query_entities(rewritten, limit=6)
    retrieval = orch.retrieve(rewritten, intent=intent, entity_terms=entity_terms)

    # 6. Build context & generate
    history_pairs_text = "\n".join(
        f"{'用户' if h['role'] == 'user' else '助手'}: {h['content']}"
        for h in history_pairs[-6:]
    ) if history_pairs else ""

    context = build_context(
        user_question=message,
        rewritten_query=rewritten,
        history_text=history_pairs_text,
        kb_evidence=retrieval["kb_evidence"],
        graph_entity_evidence=retrieval["entity_evidence"],
        graph_relation_evidence=retrieval["relation_evidence"],
        graph_community_evidence=retrieval["community_evidence"],
    )
    answer = generate_answer(context)

    # 7. Save turn
    save_turn(
        session_id,
        user_message=message,
        rewritten_query=rewritten,
        assistant_answer=answer,
        retrieved_sources=retrieval["kb_evidence"],
        retrieved_entities=retrieval["entity_evidence"],
        retrieved_relations=retrieval["relation_evidence"],
        retrieved_communities=retrieval["community_evidence"],
    )

    return {
        "answer": answer,
        "rewritten_query": rewritten,
        "intent_type": intent,
        "retrieved_sources": retrieval["kb_evidence"],
        "retrieved_entities": retrieval["entity_evidence"],
        "retrieved_relations": retrieval["relation_evidence"],
        "retrieved_communities": retrieval["community_evidence"],
        "need_retrieval": True,
        "session_id": session_id,
    }


def _process_chat_stream(session_id: str, message: str):
    """Streaming variant — yields SSE events."""
    # (Same logic as _process_chat but with streaming generator)
    history_turns = recent_history(session_id, turns=5)
    history_pairs: list[dict] = []
    for t in history_turns:
        history_pairs.append({"role": "user", "content": t["user_message"]})
        if t.get("assistant_answer"):
            history_pairs.append({"role": "assistant", "content": t["assistant_answer"]})

    if needs_rewrite(message, history_pairs):
        rewritten = rewrite_query(message, history_pairs)
    else:
        rewritten = message

    intent_result = route_intent(message)
    intent = intent_result.intent

    if intent == Intent.NO_RETRIEVAL:
        yield {"status": "chatting"}
        full = ""
        for token in generate_answer_stream(f"用户说: {message}\n请友好地简短回复。"):
            full += token
            yield {"token": token}
        save_turn(session_id, user_message=message, rewritten_query=rewritten, assistant_answer=full)
        yield {"done": True, "answer": full, "intent_type": intent, "need_retrieval": False}
        return

    yield {"status": "retrieving"}
    orch = _get_orchestrator()
    entity_terms = extract_query_entities(rewritten, limit=6)
    retrieval = orch.retrieve(rewritten, intent=intent, entity_terms=entity_terms)

    history_pairs_text = "\n".join(
        f"{'用户' if h['role'] == 'user' else '助手'}: {h['content']}"
        for h in history_pairs[-6:]
    ) if history_pairs else ""

    context = build_context(
        user_question=message,
        rewritten_query=rewritten,
        history_text=history_pairs_text,
        kb_evidence=retrieval["kb_evidence"],
        graph_entity_evidence=retrieval["entity_evidence"],
        graph_relation_evidence=retrieval["relation_evidence"],
        graph_community_evidence=retrieval["community_evidence"],
    )

    yield {"status": "generating"}
    full = ""
    for token in generate_answer_stream(context):
        full += token
        yield {"token": token}

    save_turn(
        session_id,
        user_message=message,
        rewritten_query=rewritten,
        assistant_answer=full,
        retrieved_sources=retrieval["kb_evidence"],
        retrieved_entities=retrieval["entity_evidence"],
        retrieved_relations=retrieval["relation_evidence"],
        retrieved_communities=retrieval["community_evidence"],
    )
    yield {
        "done": True,
        "answer": full,
        "intent_type": intent,
        "need_retrieval": True,
        "sources": retrieval["kb_evidence"][:5],
    }


# ── Helpers ──

async def _read_body(request: Request) -> Dict[str, Any]:
    body_bytes = await request.body()
    if not body_bytes:
        raise HTTPException(status_code=400, detail={"error": "empty body"})
    try:
        return json.loads(body_bytes.decode("utf-8", errors="replace"))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": "invalid json"})
