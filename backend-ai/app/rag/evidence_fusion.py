"""Multi-source evidence fusion using weighted Reciprocal Rank Fusion (RRF).

Combines KB BM25, KB Vector, Graph Entity, Graph Relation, and Graph Community
results into a single ranked evidence list. Weighted by intent type.
"""

import logging
from typing import Any, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger("backend-ai.fusion")


def fuse_evidence(
    kb_bm25: Optional[List[Dict]] = None,
    kb_vector: Optional[List[Dict]] = None,
    graph_entities: Optional[List[Dict]] = None,
    graph_relations: Optional[List[Dict]] = None,
    graph_communities: Optional[List[Dict]] = None,
    *,
    weights: Optional[Dict[str, float]] = None,
    k: int | None = None,
    top_k: int | None = None,
) -> List[Dict[str, Any]]:
    """Fuse multiple retrieval channels using RRF with optional per-channel weights.

    RRF formula: score(d) = Σ_c weight_c / (k + rank_c(d))

    Args:
        kb_bm25: KB BM25 results (Evidence dicts).
        kb_vector: KB Vector results.
        graph_entities: Graph entity results.
        graph_relations: Graph relation results.
        graph_communities: Graph community results.
        weights: Per-channel weight dict, keys: kb_bm25, kb_vector,
                graph_entity, graph_relation, graph_community.
        k: RRF smoothing constant (default from settings.rrf_k, or 60).
        top_k: Max results to return.
    """
    k = k or getattr(settings, "rrf_k", 60)
    top_k = top_k or getattr(settings, "qa_retrieval_top_k", 5)
    weights = weights or {}

    # Collect RRF contributions by evidence_id
    rrf_map: Dict[str, Dict] = {}

    channels = [
        ("kb_bm25", kb_bm25 or []),
        ("kb_vector", kb_vector or []),
        ("graph_entity", graph_entities or []),
        ("graph_relation", graph_relations or []),
        ("graph_community", graph_communities or []),
    ]

    for channel_name, channel_results in channels:
        w = weights.get(channel_name, 1.0)
        for rank, item in enumerate(channel_results, start=1):
            eid = str(item.get("evidence_id") or f"{channel_name}_{rank}")
            contribution = w / (k + rank)
            if eid in rrf_map:
                entry = rrf_map[eid]
                entry["rrf_score"] = float(entry["rrf_score"]) + contribution
                entry["channels"].add(channel_name)
                # Keep the higher original score
                if float(item.get("score", 0.0)) > float(entry.get("score", 0.0)):
                    entry["score"] = item.get("score", entry["score"])
            else:
                rrf_map[eid] = {
                    **item,
                    "rrf_score": contribution,
                    "channels": {channel_name},
                }

    merged = list(rrf_map.values())
    merged.sort(key=lambda x: float(x.get("rrf_score", 0.0)), reverse=True)

    result = merged[:max(1, top_k)]
    for item in result:
        item["channels"] = sorted(item["channels"])
        item["score"] = round(float(item.get("rrf_score", 0.0)), 4)

    logger.info("RRF fusion: bm25=%d vec=%d ent=%d rel=%d comm=%d → merged=%d final=%d",
                 len(kb_bm25 or []), len(kb_vector or []),
                 len(graph_entities or []), len(graph_relations or []),
                 len(graph_communities or []), len(merged), len(result))
    return result
