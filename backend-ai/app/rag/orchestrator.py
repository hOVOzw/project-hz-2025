import json
import re

from app.core.config import settings
from app.llm import OllamaClient, OllamaClientError
from app.rag.entity_resolver import build_entity_resolution_terms
from app.rag.evidence_fusion import fuse_evidence
from app.rag.graph_retriever import build_graph_context
from app.rag.index_store import load_all_chunks
from app.rag.prompts import build_system_prompt, resolve_prompt_profile
from app.rag.query_understanding import QueryUnderstanding, understand_query
from app.rag.retrievers.kb_bm25_retriever import KBBM25Retriever
from app.rag.retrievers.kb_vector_retriever import KBVectorRetriever
from app.utils.text_encoding import repair_mojibake, repair_nested

# Lazy-initialized retrievers (built once on first request)
_bm25_retriever: KBBM25Retriever | None = None
_vector_retriever: KBVectorRetriever | None = None


def _get_bm25(chunks):
    global _bm25_retriever
    if _bm25_retriever is None:
        _bm25_retriever = KBBM25Retriever(chunks)
    return _bm25_retriever


def _get_vector(chunks):
    global _vector_retriever
    if _vector_retriever is None:
        _vector_retriever = KBVectorRetriever(chunks)
    return _vector_retriever


def answer_question(question: str, mode: str | None = None, history: list[dict] | None = None) -> dict:
    history = history or []

    # 多轮对话指代词改写：将依赖上下文的问题改写为独立可检索的问题
    condensed_question = _condense_question(question, history)

    chunks = load_all_chunks()
    understanding = understand_query(condensed_question)
    graph_context = repair_nested(build_graph_context(condensed_question))
    resolved_names = _merge_terms(_resolved_entity_names(graph_context), list(understanding.places))

    # BM25 + Vector parallel retrieval
    bm25_hits = _get_bm25(chunks).search(condensed_question, top_k=10)
    vector_hits = _get_vector(chunks).search(condensed_question, top_k=10, entity_terms=resolved_names)

    # RRF fusion
    matches = fuse_evidence(kb_bm25=bm25_hits, kb_vector=vector_hits, top_k=settings.qa_retrieval_top_k)

    best_vs = max(
        (float(m.get("normalized_score", 0) or 0) for m in matches),
        default=0,
    )
    is_multiturn_aq = bool(history)
    if not matches or (best_vs < settings.qa_vector_min_score and not is_multiturn_aq):
        return _build_refusal_response(question, graph_context, understanding)

    sources = _build_sources(matches)
    common_payload = {
        "sources": sources,
        "knowledge_path": _build_knowledge_path(question, matches, graph_context),
        "normalization": _build_normalization_items(graph_context),
        "query_understanding": understanding.to_dict(),
    }

    profile = resolve_prompt_profile(question, mode)
    prompt = _build_prompt(condensed_question, matches, graph_context, profile.mode, understanding, history or [])
    system = build_system_prompt(profile)

    answer = OllamaClient(model=settings.qa_model).generate(prompt, system=system, think=settings.qa_think)
    answer = _normalize_answer(answer)
    answer = _canonicalize_answer_text(answer, graph_context)

    return _finalize_answer_payload(answer, common_payload, question, graph_context)


def answer_question_stream(question: str, mode: str | None = None, history: list[dict] | None = None):
    """Streaming variant: yields status + tokens from Ollama as they are generated."""
    history = history or []

    yield {"status": "condensing"}
    condensed_question = _condense_question(question, history)


    yield {"status": "loading"}
    chunks = load_all_chunks()

    understanding = understand_query(condensed_question)

    yield {"status": "graph"}
    graph_context = repair_nested(build_graph_context(condensed_question))
    resolved_names = _merge_terms(_resolved_entity_names(graph_context), list(understanding.places))

    yield {"status": "retrieving"}
    # BM25 + Vector parallel retrieval
    bm25_hits = _get_bm25(chunks).search(condensed_question, top_k=10)
    vector_hits = _get_vector(chunks).search(condensed_question, top_k=10, entity_terms=resolved_names)

    # RRF fusion
    matches = fuse_evidence(kb_bm25=bm25_hits, kb_vector=vector_hits, top_k=settings.qa_retrieval_top_k)

    # Use normalized_score (original vector similarity) for refusal, not RRF score
    best_vs = max(
        (float(m.get("normalized_score", 0) or 0) for m in matches),
        default=0,
    )
    is_multiturn = bool(history)
    if not matches or (best_vs < settings.qa_vector_min_score and not is_multiturn):
        refusal = _build_refusal_response(question, graph_context, understanding)
        yield {"token": refusal["answer"]}
        yield {"done": True, "sources": [], "knowledge_path": [], "answer": refusal["answer"]}
        return

    sources = _build_sources(matches)
    profile = resolve_prompt_profile(question, mode)
    prompt = _build_prompt(condensed_question, matches, graph_context, profile.mode, understanding, history)
    system = build_system_prompt(profile)

    yield {"status": "generating"}
    full_answer = ""
    for token in OllamaClient(model=settings.qa_model).generate_stream(prompt, system=system, think=settings.qa_think):
        full_answer += token
        yield {"token": token}

    full_answer = _normalize_answer(full_answer)
    full_answer = _canonicalize_answer_text(full_answer, graph_context)
    final = _finalize_answer_payload(full_answer, {"sources": sources, "knowledge_path": [], "normalization": []}, question, graph_context)
    yield {"done": True, "sources": final.get("sources", []), "knowledge_path": final.get("knowledge_path", []), "answer": full_answer, "condensed_question": condensed_question}


def _build_refusal_response(question: str, graph_context: dict, understanding: QueryUnderstanding) -> dict:
    refusal_text = (
        "抱歉，当前知识库中没有与您问题相关的信息，我无法提供准确的回答。"
        "建议您尝试换个说法提问，或提供更具体的地点、景点名称。"
    )
    return {
        "answer": refusal_text,
        "sources": [],
        "knowledge_path": [],
        "normalization": _build_normalization_items(graph_context),
        "query_understanding": understanding.to_dict(),
    }


def _finalize_answer_payload(answer: str, payload: dict, question: str, graph_context: dict) -> dict:
    final_payload = repair_nested(dict(payload))
    answer = repair_mojibake(answer).strip()
    raw_paths = [str(item) for item in (final_payload.get("knowledge_path") or []) if str(item or "").strip()]
    final_payload["knowledge_path"] = _summarize_knowledge_path(
        question=question,
        answer=answer,
        raw_paths=raw_paths,
        sources=final_payload.get("sources") or [],
        graph_context=graph_context,
    )
    return {"answer": answer, **final_payload}


def _summarize_knowledge_path(
    *,
    question: str,
    answer: str,
    raw_paths: list[str],
    sources: list[dict],
    graph_context: dict,
) -> list[str]:
    if not raw_paths:
        return []

    fallback = _fallback_knowledge_path_summary(raw_paths, sources, graph_context)
    if not settings.knowledge_path_summary_enabled:
        return fallback

    prompt = _build_knowledge_path_summary_prompt(question, answer, raw_paths, sources, graph_context)
    try:
        model_answer = OllamaClient(model=settings.knowledge_path_summary_model).generate(
            prompt,
            system=_knowledge_path_summary_system_prompt(),
            think=False,
            timeout_sec=settings.knowledge_path_summary_timeout_sec,
        )
    except (OllamaClientError, TypeError):
        return fallback

    summarized = _parse_knowledge_path_summary(model_answer)
    return summarized or fallback


def _knowledge_path_summary_system_prompt() -> str:
    return (
        "你是文旅知识图谱解释助手。你的任务是把技术化的检索路径、实体关系和文档来源，"
        "整理成普通用户能看懂的一条知识路径。只输出 JSON 字符串数组，不要输出 Markdown。"
    )


def _build_knowledge_path_summary_prompt(
    question: str,
    answer: str,
    raw_paths: list[str],
    sources: list[dict],
    graph_context: dict,
) -> str:
    path_text = "\n".join(f"{index}. {item}" for index, item in enumerate(raw_paths[:30], start=1))
    source_text = "\n".join(
        "{index}. doc_id={doc_id}, page={page}, section={section}, preview={preview}".format(
            index=index,
            doc_id=item.get("doc_id") or "-",
            page=item.get("page") or "-",
            section=item.get("section_title") or "-",
            preview=str(item.get("context_preview") or item.get("text_preview") or "")[:180],
        )
        for index, item in enumerate(sources[:10], start=1)
    )
    relation_text = "\n".join(
        f"{index}. {item.get('from')} -[{item.get('type')}]-> {item.get('to')}"
        for index, item in enumerate((graph_context.get("relations") or [])[:20], start=1)
    )
    entity_text = "、".join(
        f"{item.get('name')}({item.get('type')})" for item in (graph_context.get("entities") or [])[:20]
    )
    return f"""请把下面的知识路径整理成 1 条清楚、简短、可展示给用户的中文说明。

输出要求:
- 只输出 JSON 数组，例如 ["从问题中识别出核心实体：西湖，并在文档中检索到其位置相关信息。"]
- 最多输出 {max(1, settings.knowledge_path_summary_max_items)} 条。
- 不要出现 chunk_id、parent_id、内部接口名等技术字段。
- 不要编造输入中不存在的实体或关系。

用户问题:
{question}

最终回答:
{str(answer or "")[:800]}

图谱实体:
{entity_text or "无"}

图谱关系:
{relation_text or "无"}

文档来源:
{source_text or "无"}

原始知识路径:
{path_text}
"""


def _parse_knowledge_path_summary(text: str) -> list[str]:
    cleaned = str(text or "").strip()
    if not cleaned:
        return []
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    json_text = cleaned
    if "[" in cleaned and "]" in cleaned:
        json_text = cleaned[cleaned.find("["): cleaned.rfind("]") + 1]
    try:
        data = json.loads(json_text)
    except ValueError:
        data = None

    if isinstance(data, list):
        items = [str(item).strip() for item in data if str(item or "").strip()]
    else:
        items = [
            re.sub(r"^\s*[-*]?\s*\d+[.)、]?\s*", "", line).strip()
            for line in cleaned.splitlines()
            if line.strip()
        ]
    return _normalize_knowledge_path_summary_items(items)


def _fallback_knowledge_path_summary(raw_paths: list[str], sources: list[dict], graph_context: dict) -> list[str]:
    items: list[str] = []
    for relation in graph_context.get("relations") or []:
        source = str(relation.get("from") or "").strip()
        rel_type = str(relation.get("type") or "相关").strip()
        target = str(relation.get("to") or "").strip()
        if source and target:
            items.append(f"图谱关系：{source} --{rel_type}--> {target}")

    for source in sources:
        doc_id = source.get("doc_id") or "-"
        page = source.get("page") or "-"
        section = str(source.get("section_title") or "").strip()
        suffix = f"，章节：{section}" if section else ""
        items.append(f"文档依据：检索到文档 {doc_id} 第 {page} 页的相关片段{suffix}")

    for raw in raw_paths:
        if "doc:" not in raw and raw not in items:
            items.append(raw)
        elif "doc:" in raw:
            doc_match = re.search(r"doc:([^ ]+)", raw)
            page_match = re.search(r"page:([^ ]+)", raw)
            doc_id = doc_match.group(1) if doc_match else "-"
            page = page_match.group(1) if page_match else "-"
            items.append(f"文档依据：命中文档 {doc_id} 第 {page} 页的片段")

    return _normalize_knowledge_path_summary_items(items)


def _normalize_knowledge_path_summary_items(items: list[str]) -> list[str]:
    max_items = max(1, settings.knowledge_path_summary_max_items)
    normalized: list[str] = []
    for item in items:
        text = repair_mojibake(str(item or "")).strip().strip('"').strip("'")
        text = re.sub(r"\s+", " ", text)
        if not text or text in normalized:
            continue
        if len(text) > 120:
            text = text[:117].rstrip() + "..."
        normalized.append(text)
        if len(normalized) >= max_items:
            break
    return normalized


def _merge_terms(*term_groups: list[str]) -> list[str]:
    terms: list[str] = []
    for group in term_groups:
        for item in group:
            value = str(item or "").strip()
            if value and value not in terms:
                terms.append(value)
    return terms


def _resolved_entity_names(graph_context: dict) -> list[str]:
    names: list[str] = []
    for value in build_entity_resolution_terms(graph_context.get("resolved_entities") or []):
        if value not in names:
            names.append(value)
    for item in graph_context.get("entities") or []:
        name = str(item.get("name") or "").strip()
        if name and name not in names:
            names.append(name)
    for item in graph_context.get("query_entities") or []:
        name = str(item or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _build_sources(matches: list[dict]) -> list[dict]:
    sources: list[dict] = []
    for item in matches:
        text = str(item.get("text") or item.get("content") or "").strip()
        sources.append(
            repair_nested(
                {
                    "doc_id": item.get("doc_id"),
                    "chunk_id": item.get("chunk_id"),
                    "parent_id": item.get("parent_id"),
                    "section_title": item.get("section_title"),
                    "page": item.get("page"),
                    "file_path": item.get("file_path"),
                    "score": round(float(item.get("score", 0.0)), 4),
                    "lexical_score": round(float(item.get("lexical_score", 0.0)), 4),
                    "vector_score": round(float(item.get("vector_score", 0.0)), 4),
                    "entity_score": round(float(item.get("entity_score", 0.0)), 4),
                    "graph_score": round(float(item.get("graph_score", 0.0)), 4),
                    "resolved_entities": item.get("resolved_entities") or [],
                    "entity_filter_pass": bool(item.get("entity_filter_pass", True)),
                    "raw_vector_score": round(float(item.get("raw_vector_score", 0.0)), 4),
                    "matched_terms": item.get("matched_terms") or {},
                    "text": str(item.get("context_text") or item.get("content") or text)[:300],
                    "text_preview": str(item.get("context_text") or item.get("content") or text)[:300],
                    "context_preview": str(item.get("context_text") or item.get("content") or "")[:300],
                }
            )
        )
    return sources


def _build_knowledge_path(question: str, matches: list[dict], graph_context: dict) -> list[str]:
    paths: list[str] = []
    for item in matches:
        paths.append(
            "question:{question} -> doc:{doc_id} -> parent:{parent_id} -> chunk:{chunk_id} -> page:{page}".format(
                question=question,
                doc_id=item.get("doc_id"),
                parent_id=item.get("parent_id"),
                chunk_id=item.get("chunk_id"),
                page=item.get("page"),
            )
        )
    for item in graph_context.get("knowledge_path") or []:
        paths.append(str(item))
    return paths


def _build_prompt(
    question: str,
    matches: list[dict],
    graph_context: dict,
    mode: str,
    understanding: QueryUnderstanding,
    history: list[dict],
) -> str:
    context = _format_chunks(matches)
    graph_text = _format_graph(graph_context)
    history_text = _format_history(history, question)

    parts = [history_text, context]
    parts.append(f"用户问题: {question}")

    if graph_text and graph_text != "无":
        parts.append(f"（以下为知识图谱补充信息，仅供参考，优先使用上述文档内容回答）:\n{graph_text}")

    return "\n\n".join(parts)


def _normalize_answer(answer: str) -> str:
    text = repair_mojibake(str(answer or "")).strip()
    if not text:
        raise OllamaClientError("qwen3:14b returned empty answer")
    text = _strip_evidence_from_answer(text)
    if text.startswith("结论："):
        text = text.removeprefix("结论：").strip()
    if not text:
        raise OllamaClientError("qwen3:14b returned answer without usable content")
    return text


def _strip_evidence_from_answer(answer: str) -> str:
    blocked_prefixes = (
        "依据",
        "参考",
        "来源",
        "知识库证据",
        "文本证据",
        "图谱证据",
        "关联路径",
    )
    lines: list[str] = []
    skipping = False
    for raw_line in str(answer or "").splitlines():
        line = raw_line.strip()
        if not line:
            skipping = False
            lines.append(raw_line)
            continue
        normalized = line.lstrip("-*0123456789.、）) ")
        if normalized.startswith(blocked_prefixes):
            skipping = True
            continue
        if skipping and ("doc_id" in line or "chunk_id" in line or "page" in line or "图谱" in line):
            continue
        if "[doc" in line or "chunk_id" in line or "doc_id" in line:
            continue
        skipping = False
        lines.append(raw_line)
    return "\n".join(lines).strip()


def _safe_truncate(text: str, max_chars: int) -> str:
    """Truncate text at the nearest sentence boundary before max_chars.
    Falls back to hard cut if no sentence marker is found in the last 30% of the budget."""
    if len(text) <= max_chars:
        return text
    # Search for sentence end markers (。！？!?) within the last 30% before max_chars
    search_start = int(max_chars * 0.7)
    for i in range(max_chars, search_start - 1, -1):
        if text[i - 1] in "。！？!?":
            return text[:i]
    # No boundary found, hard cut at max_chars
    return text[:max_chars]


def _format_chunks(matches: list[dict]) -> str:
    if not matches:
        return "（无相关文档）"

    max_chunks = 5
    per_chunk = settings.qa_parent_context_chars  # 900, matches retrieval context size
    texts: list[str] = []
    for item in matches[:max_chunks]:
        text = repair_mojibake(
            str(item.get("context_text") or item.get("parent_text")
                or item.get("content") or item.get("text") or "")
        ).strip()
        if not text:
            continue
        if len(text) > per_chunk:
            text = _safe_truncate(text, per_chunk)
        texts.append(text)

    if not texts:
        return "（无相关文档）"
    return "<context>\n" + "\n\n".join(texts) + "\n</context>"


def _condense_question(question: str, history: list[dict]) -> str:
    """多轮对话指代词改写：将依赖上下文的问题改写为独立可检索的问题，

    通过解析对话历史中的指代词（如"它"、"刚才那个"）为具体实体名称来实现。"""
    if not history:
        return question

    history_text = "\n".join(
        f"{'用户' if item['role'] == 'user' else '助手'}: {item['content']}" for item in history[-8:]
    )
    prompt = f"""你是一个查询改写助手。根据对话历史和用户的当前问题，把当前问题改写为一个独立、自包含的问题，以便无关上下文的检索系统能正确理解。

规则：
- 如果用户问题中包含指代（如"第一个"、"它"、"刚才那个"），请解析为具体实体名称。
- 如果用户问题是独立的、不需要上下文就能理解，请原样返回。
- 只输出改写后的问题文本，不要输出其他内容。

对话历史：
{history_text}

用户当前问题: {question}

改写后的问题:"""

    try:
        result = OllamaClient(model=settings.qa_model).generate(
            prompt, system="你是一个精确的查询改写助手。只输出改写后的问题。", think=False, timeout_sec=30
        )
        condensed = str(result or "").strip()
        if condensed and len(condensed) >= 2:
            return condensed
    except Exception:
        pass
    return question


def _format_history(history: list[dict], current_question: str) -> str:
    if not history:
        return f"用户问题:\n{current_question}"
    lines = ["对话历史（请结合上下文理解用户当前问题中的指代和省略）:"]
    for item in history:
        role_label = "用户" if item["role"] == "user" else "助手"
        lines.append(f"{role_label}: {item['content']}")
    lines.append(f"用户当前问题: {current_question}")
    return "\n".join(lines)


def _format_graph(graph_context: dict) -> str:
    entities = graph_context.get("entities") or []
    relations = graph_context.get("relations") or []
    if not entities and not relations:
        return "无"

    # Limit graph data: 5 entities + 5 relations is enough context.
    # More than that and the model starts dumping raw entity names as answers.
    max_entities = 5
    max_relations = 5

    lines: list[str] = []
    if entities:
        names = [str(item.get("name") or "").strip() for item in entities[:max_entities]]
        names = [n for n in names if n]
        if names:
            lines.append("相关实体：" + "、".join(names))
    if relations:
        relation_text = []
        for item in relations[:max_relations]:
            src = str(item.get("from") or "").strip()
            dst = str(item.get("to") or "").strip()
            rtype = str(item.get("type") or "").strip()
            if src and dst:
                relation_text.append(f"{src} -{rtype}-> {dst}")
        if relation_text:
            lines.append("相关关系：" + "；".join(relation_text))
    return "\n".join(lines) if lines else "无"


def _format_normalization(graph_context: dict) -> str:
    lines = [f"- {item}" for item in _build_normalization_items(graph_context)]
    return "\n".join(lines) if lines else "无"


def _build_normalization_items(graph_context: dict) -> list[str]:
    items: list[str] = []
    for item in graph_context.get("resolved_entities") or []:
        query = str(item.get("query") or "").strip()
        resolved = str(item.get("resolved") or "").strip()
        if query and resolved and query != resolved:
            items.append(f"用户问题实体：{query} -> {resolved}")
    for item in graph_context.get("entities") or []:
        original = str(item.get("original_name") or "").strip()
        resolved = str(item.get("name") or "").strip()
        if original and resolved and original != resolved:
            value = f"图谱实体：{original} -> {resolved}"
            if value not in items:
                items.append(value)
    for item in graph_context.get("relations") or []:
        original = str(item.get("original_type") or "").strip()
        resolved = str(item.get("type") or "").strip()
        if original and resolved and original != resolved:
            value = f"图谱关系：{original} -> {resolved}"
            if value not in items:
                items.append(value)
    return items


def _build_answer_alias_pairs(graph_context: dict) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in graph_context.get("resolved_entities") or []:
        query = str(item.get("query") or "").strip()
        resolved = str(item.get("resolved") or "").strip()
        if query and resolved and query != resolved and (query, resolved) not in seen:
            seen.add((query, resolved))
            pairs.append((query, resolved))
    for item in graph_context.get("entities") or []:
        query = str(item.get("original_name") or "").strip()
        resolved = str(item.get("name") or "").strip()
        if query and resolved and query != resolved and (query, resolved) not in seen:
            seen.add((query, resolved))
            pairs.append((query, resolved))
    return sorted(pairs, key=lambda pair: len(pair[0]), reverse=True)


def _canonicalize_answer_text(answer: str, graph_context: dict) -> str:
    text = str(answer or "").strip()
    if not text:
        return text
    for original, canonical in _build_answer_alias_pairs(graph_context):
        if original in text:
            text = text.replace(original, canonical)
    return text
