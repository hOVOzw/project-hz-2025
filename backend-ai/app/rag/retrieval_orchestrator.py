"""根据意图路由结果并行调度多路检索器，汇总后交给证据融合模块处理。"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.rag.community_retriever import retrieve_communities
from app.rag.evidence_fusion import fuse_evidence
from app.rag.intent_router import Intent, intent_weights, retrievers_for_intent
from app.rag.retrievers.kb_bm25_retriever import KBBM25Retriever
from app.rag.retrievers.kb_vector_retriever import KBVectorRetriever

logger = logging.getLogger("backend-ai.orchestrator")


class RetrievalOrchestrator:
    """Coordinates multi-channel retrieval, fusion, and evidence assembly."""

    def __init__(self, chunks: List[Dict]):
        self._chunks = chunks
        self._bm25 = KBBM25Retriever(chunks)
        self._vector = KBVectorRetriever(chunks)

    def retrieve(
        self,
        rewritten_query: str,
        *,
        intent: str = Intent.FACTUAL_QA,
        entity_terms: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Run multi-channel retrieval and return structured results.

        Returns:
            dict with keys: kb_evidence, entity_evidence, relation_evidence,
            community_evidence, fused_evidence, intent, weights
        """
        routes = retrievers_for_intent(intent)
        weights = intent_weights(intent)

        results: Dict[str, list] = {
            "bm25": [],
            "vector": [],
            "entity": [],
            "relation": [],
            "community": [],
        }

        # Build task list
        tasks: Dict[str, callable] = {}
        if routes["bm25"]:
            tasks["bm25"] = lambda: self._bm25.search(rewritten_query, top_k=10)
        if routes["vector"]:
            tasks["vector"] = lambda: self._vector.search(
                rewritten_query, top_k=10, entity_terms=entity_terms,
            )
        if routes["entity"]:
            tasks["entity"] = lambda: self._fetch_graph_entities(rewritten_query)
        if routes["relation"]:
            tasks["relation"] = lambda: self._fetch_graph_relations(rewritten_query)
        if routes["community"]:
            tasks["community"] = lambda: retrieve_communities(rewritten_query, top_k=3)

        # Parallel execution
        with ThreadPoolExecutor(max_workers=5) as ex:
            futures = {ex.submit(fn): name for name, fn in tasks.items()}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    results[name] = future.result() or []
                    logger.debug("retriever %s: %d results", name, len(results[name]))
                except Exception as exc:
                    logger.warning("retriever %s failed: %s", name, exc)
                    results[name] = []

        # Fuse
        fused = fuse_evidence(
            kb_bm25=results["bm25"],
            kb_vector=results["vector"],
            graph_entities=results["entity"],
            graph_relations=results["relation"],
            graph_communities=results["community"],
            weights=weights,
        )

        return {
            "kb_evidence": results["bm25"] + results["vector"],
            "entity_evidence": results["entity"],
            "relation_evidence": results["relation"],
            "community_evidence": results["community"],
            "fused_evidence": fused,
            "intent": intent,
            "weights": weights,
        }

    def _fetch_graph_entities(self, query: str) -> List[Dict]:
        """Fetch graph entities via build_graph_context."""
        from app.rag.graph_retriever import build_graph_context
        ctx = build_graph_context(query)
        entities = ctx.get("entities") or []
        return [
            {
                "evidence_id": f"graph_entity_{e.get('id', i)}",
                "evidence_type": "graph_entity",
                "retriever_type": "graph_entity",
                "name": e.get("name", ""),
                "type": e.get("type", ""),
                "description": e.get("description", ""),
                "score": 1.0,
                "rank": i + 1,
            }
            for i, e in enumerate(entities[:10])
        ]

    def _fetch_graph_relations(self, query: str) -> List[Dict]:
        """Fetch graph relations via build_graph_context."""
        from app.rag.graph_retriever import build_graph_context
        ctx = build_graph_context(query)
        relations = ctx.get("relations") or []
        return [
            {
                "evidence_id": f"graph_relation_{i}",
                "evidence_type": "graph_relation",
                "retriever_type": "graph_relation",
                "from": r.get("from", ""),
                "type": r.get("type", ""),
                "to": r.get("to", ""),
                "score": 1.0,
                "rank": i + 1,
            }
            for i, r in enumerate(relations[:10])
        ]

    def rebuild_indexes(self):
        """Rebuild all local indexes (called after chunk update)."""
        self._bm25.rebuild(self._chunks)
