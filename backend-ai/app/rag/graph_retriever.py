from app.core.config import settings
from app.graph import GraphAdapterError, query_graph
from app.rag.entity_resolver import extract_query_entities, normalize_graph_payload, resolve_query_entities


def build_graph_context(
    question: str,
    *,
    query_graph_fn=query_graph,
    max_entity_queries: int = 4,
) -> dict:
    if not settings.qa_graph_enabled:
        query_entities = extract_query_entities(question, limit=max_entity_queries)
        return {
            "status": "ok",
            "query": question,
            "query_entities": query_entities,
            "resolved_entities": resolve_query_entities(query_entities, limit=max_entity_queries),
            "entities": [],
            "relations": [],
            "knowledge_path": [],
        }

    query_entities = extract_query_entities(question, limit=max_entity_queries)
    resolved_entities = resolve_query_entities(query_entities, limit=max_entity_queries)
    seed_queries = [str(item.get("resolved") or "").strip() for item in resolved_entities if item.get("resolved")]
    if question not in seed_queries:
        seed_queries.append(question)

    # Use multi-seed direct query when enabled
    if settings.llm_graph_builder_direct and seed_queries:
        try:
            from app.graph.adapter import _query_graph_direct_multi
            payload = _query_graph_direct_multi(seed_queries)
            raw_entities = payload.get("entities") or []
            raw_relations = payload.get("relations") or []
            raw_paths = payload.get("knowledge_path") or []
        except Exception:
            raw_entities, raw_relations, raw_paths = [], [], []
    else:
        raw_entities: list[dict] = []
        raw_relations: list[dict] = []
        raw_paths: list[str] = []
        for seed in seed_queries:
            try:
                payload = query_graph_fn(seed)
            except GraphAdapterError:
                continue

            raw_entities.extend(payload.get("entities") or [])
            raw_relations.extend(payload.get("relations") or [])
            raw_paths.extend(payload.get("knowledge_path") or [])

    merged_entities, merged_relations, knowledge_path = normalize_graph_payload(
        raw_entities,
        raw_relations,
        raw_paths,
    )

    return {
        "status": "ok",
        "query": question,
        "query_entities": query_entities,
        "resolved_entities": resolved_entities,
        "entities": merged_entities,
        "relations": merged_relations,
        "knowledge_path": knowledge_path,
    }
