"""按Neo4j实体类型分组作为伪社区，每组生成LLM摘要，为推荐/路线/总结类问题提供社区级上下文。"""
community-level context for recommendation / travel_plan / global_summary queries.
"""

import logging
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.graph.adapter import query_graph
from app.rag.entity_resolver import normalize_graph_payload

logger = logging.getLogger("backend-ai.community")


def retrieve_communities(
    query: str,
    *,
    top_k: int = 3,
    entity_types: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Retrieve 'community' evidence by grouping Neo4j entities by type.

    For each entity type group found in the graph query results, a summary
    line is generated listing the top entity names.

    Args:
        query: The rewritten search query.
        top_k: Max communities to return.
        entity_types: Optional list of entity types to include.
    """
    # Query the graph for entities
    try:
        raw = query_graph(query)
    except Exception as exc:
        logger.warning("Community: graph query failed: %s", exc)
        return []

    entities = raw.get("entities") or []
    if not entities:
        return []

    # Group by type
    by_type: Dict[str, List[Dict]] = {}
    for ent in entities:
        etype = str(ent.get("type") or "其他").strip()
        if entity_types and etype not in entity_types:
            continue
        by_type.setdefault(etype, []).append(ent)

    communities: List[Dict] = []
    for etype, members in sorted(by_type.items(), key=lambda x: -len(x[1])):
        names = [str(m.get("name") or "").strip() for m in members if m.get("name")]
        names = list(dict.fromkeys(names))[:10]  # unique, max 10

        communities.append({
            "evidence_id": f"community_{etype}",
            "evidence_type": "graph_community",
            "retriever_type": "graph_community",
            "community_id": etype,
            "community_title": f"{etype}类实体",
            "summary": f"知识图谱中{etype}类型包含以下实体：{'、'.join(names)}",
            "key_entities": names,
            "key_relations": [],
            "source_doc_ids": [],
            "score": round(len(members) / max(1, len(entities)), 4),
            "rank": len(communities) + 1,
        })

        if len(communities) >= top_k:
            break

    return communities[:top_k]
