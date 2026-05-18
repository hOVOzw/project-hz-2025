"""字段加权BM25检索器。jieba分词+杭州文旅词典+查询扩展+rank_bm25打分，纯关键词检索。"""
"""

import logging
import threading
import time
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from app.rag.query.text_preprocessor import (
    DOMAIN_WORDS,
    expand_query,
    preprocess_text,
    tokenize,
)

logger = logging.getLogger("backend-ai.bm25")

_LOCK = threading.Lock()
_INDEX: Optional[BM25Okapi] = None
_INDEXED_CHUNKS: Optional[List[Dict]] = None
_INDEX_FINGERPRINT: Optional[int] = None


class KBBM25Retriever:
    """Field-weighted BM25 retriever for KB chunks.

    Builds index on initialization. Caches in memory for fast retrieval.
    Supports query expansion, metadata filtering, and debug logging.
    """

    def __init__(self, chunks: List[Dict]):
        self._chunks = chunks
        self._bm25: Optional[BM25Okapi] = None
        self._tokenized: Optional[List[List[str]]] = None
        self._build()

    # ── Index construction ──

    def _build_index_text(self, chunk: Dict) -> str:
        """Construct a field-weighted text for BM25 indexing.

        Weights are applied by repeating text segments:
          title ×3, section ×2, entities ×3, keywords ×2, content ×1
        """
        title = str(chunk.get("section_title") or chunk.get("title") or "").strip()
        section = str(chunk.get("section_title") or "").strip()
        content = str(chunk.get("text") or chunk.get("content") or "").strip()
        metadata = chunk.get("metadata") or {}
        entities = metadata.get("entities") or []
        keywords = metadata.get("keywords") or []

        entity_text = " ".join(str(e) for e in entities if e)
        kw_text = " ".join(str(k) for k in keywords if k)

        parts: list[str] = []
        for _ in range(3):
            if title:
                parts.append(title)
        for _ in range(2):
            if section:
                parts.append(section)
        for _ in range(3):
            if entity_text:
                parts.append(entity_text)
        for _ in range(2):
            if kw_text:
                parts.append(kw_text)
        if content:
            parts.append(content)
        return " ".join(parts)

    def _build(self):
        """Build (or rebuild) the BM25 index from current chunks."""
        start = time.time()
        texts = [self._build_index_text(c) for c in self._chunks]
        self._tokenized = [tokenize(t) for t in texts]
        try:
            self._bm25 = BM25Okapi(self._tokenized, k1=1.2, b=0.75, epsilon=0.25)
        except ValueError:
            logger.warning("BM25: corpus too small or empty, index not created")
            self._bm25 = None
            return
        elapsed = (time.time() - start) * 1000
        logger.info("BM25 index built: %d chunks in %.0fms (avgdl=%.0f)",
                     len(self._chunks), elapsed, self._bm25.avgdl)

    def rebuild(self, chunks: List[Dict]):
        """Rebuild the index with new chunks (e.g. after doc upload)."""
        self._chunks = list(chunks)
        self._build()

    # ── Search ──

    def search(
        self,
        query: str,
        top_k: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """Search chunks by BM25 score.

        Args:
            query: The (possibly rewritten) search query.
            top_k: Max results to return (default 10).
            metadata_filter: Optional dict of {field: value} to filter chunks.

        Returns:
            List of Evidence dicts sorted by BM25 score descending.
        """
        if self._bm25 is None or not self._chunks:
            return []

        t0 = time.time()
        expanded = expand_query(query)
        tokens = tokenize(expanded)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        if len(scores) != len(self._chunks):
            return []

        # Pair, filter, sort
        results: List[tuple[int, float]] = []
        for i, (chunk, score) in enumerate(zip(self._chunks, scores)):
            if score <= 0:
                continue
            if metadata_filter and not self._match_filter(chunk, metadata_filter):
                continue
            results.append((i, float(score)))

        results.sort(key=lambda x: -x[1])
        elapsed_ms = round((time.time() - t0) * 1000, 2)

        # Build Evidence output
        evidence: List[Dict] = []
        seen_doc_ids: Dict[int, int] = {}  # doc_id → count, cap at 3 per doc
        for rank, (idx, score) in enumerate(results[:top_k], start=1):
            chunk = self._chunks[idx]
            doc_id = chunk.get("doc_id")

            # Per-doc cap: max 3 chunks from the same document
            doc_count = seen_doc_ids.get(doc_id, 0)
            if doc_count >= 3:
                continue
            seen_doc_ids[doc_id] = doc_count + 1

            # Compute matched terms (tokens that actually appear in this chunk)
            haystack = self._tokenized[idx]
            matched = [t for t in tokens if t in haystack][:10]

            evidence.append({
                "evidence_id": f"kb_bm25_{chunk.get('chunk_id', idx)}",
                "evidence_type": "kb_chunk",
                "retriever_type": "kb_bm25",
                "chunk_id": chunk.get("chunk_id", ""),
                "doc_id": doc_id,
                "title": str(chunk.get("section_title") or ""),
                "section": str(chunk.get("section_title") or ""),
                "content": str(chunk.get("text") or ""),
                "source": str(chunk.get("file_path") or ""),
                "score": round(score, 4),
                "normalized_score": round(score / max(1, scores.max()) if hasattr(scores, 'max') else 0, 4),
                "rank": rank,
                "matched_terms": matched,
                "query": query,
                "expanded_query": expanded if expanded != query else "",
                "metadata": chunk.get("metadata") or {},
                "_elapsed_ms": elapsed_ms,
            })

        logger.debug("BM25: query=%r → %d results in %s ms (expanded=%r)",
                      query[:80], len(evidence), elapsed_ms,
                      expanded[:120] if expanded != query else "")
        return evidence

    def _match_filter(self, chunk: Dict, filtr: Dict[str, Any]) -> bool:
        for key, value in filtr.items():
            chunk_val = chunk.get(key)
            if chunk_val is None:
                meta = chunk.get("metadata") or {}
                chunk_val = meta.get(key)
            if chunk_val is None:
                return False
            if isinstance(value, list):
                if chunk_val not in value:
                    return False
            elif str(chunk_val) != str(value):
                return False
        return True
