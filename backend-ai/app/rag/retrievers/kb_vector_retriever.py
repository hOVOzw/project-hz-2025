"""向量语义检索器，封装retriever.py，输出统一Evidence格式供融合模块使用。"""
"""

from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.rag.retriever import retrieve_top_chunks


class KBVectorRetriever:
    """Thin wrapper around the existing hybrid vector+lexical retriever.

    Adapts retrieve_top_chunks() output to the Evidence format expected
    by EvidenceFusion and ContextBuilder.
    """

    def __init__(self, chunks: List[Dict]):
        self._chunks = chunks

    def search(
        self,
        query: str,
        top_k: int = 10,
        entity_terms: Optional[List[str]] = None,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """Vector+lexical hybrid retrieval, returning Evidence dicts."""
        matches = retrieve_top_chunks(
            query,
            self._chunks,
            top_k=top_k,
            entity_terms=entity_terms or [],
            retrieval_query=query,
        )
        if not matches:
            return []

        evidence: List[Dict] = []
        for rank, chunk in enumerate(matches, start=1):
            score = float(chunk.get("score", 0.0))
            text = str(chunk.get("context_text") or chunk.get("parent_text") or chunk.get("text") or "")
            matched = chunk.get("matched_terms") or {}

            if metadata_filter and not self._match_filter(chunk, metadata_filter):
                continue

            evidence.append({
                "evidence_id": f"kb_vector_{chunk.get('chunk_id', rank)}",
                "evidence_type": "kb_chunk",
                "retriever_type": "kb_vector",
                "chunk_id": chunk.get("chunk_id", ""),
                "doc_id": chunk.get("doc_id"),
                "title": str(chunk.get("section_title") or ""),
                "section": str(chunk.get("section_title") or ""),
                "content": text[:settings.qa_parent_context_chars] if text else "",
                "source": str(chunk.get("file_path") or ""),
                "score": round(score, 4),
                "normalized_score": round(
                    float(chunk.get("vector_score", 0.0)), 4
                ),
                "rank": rank,
                "matched_terms": list(matched.get("phrases", []))[:10],
                "query": query,
                "expanded_query": "",
                "metadata": chunk.get("metadata") or {},
            })
        return evidence

    def _match_filter(self, chunk: Dict, filtr: Dict[str, Any]) -> bool:
        for key, value in filtr.items():
            chunk_val = chunk.get(key)
            if chunk_val is None:
                chunk_val = (chunk.get("metadata") or {}).get(key)
            if chunk_val is None:
                return False
            if isinstance(value, list):
                if chunk_val not in value:
                    return False
            elif str(chunk_val) != str(value):
                return False
        return True
