import math
import re
from typing import Dict, List, Set

from app.core.config import settings
from app.llm.embedding_client import embed_texts


LOCATION_MARKERS = (
    "在哪",
    "在哪里",
    "位置",
    "地址",
    "坐标",
    "经度",
    "纬度",
    "位于",
    "怎么去",
)

LOCATION_FIELD_MARKERS = (
    "address:",
    "district_name:",
    "city_name:",
    "longitude:",
    "latitude:",
    "地址",
    "区县",
    "城市",
    "坐标",
    "经度",
    "纬度",
)


def _han_sequences(text: str) -> list[str]:
    return re.findall(r"[\u4e00-\u9fff]{2,}", text or "")


def _query_phrases(question: str) -> list[str]:
    phrases: list[str] = []
    for phrase in _han_sequences(question):
        if len(phrase) >= 2 and phrase not in phrases:
            phrases.append(phrase)

    cleaned = str(question or "")
    for marker in LOCATION_MARKERS:
        cleaned = cleaned.replace(marker, " ")
    for phrase in _han_sequences(cleaned):
        if len(phrase) >= 2 and phrase not in phrases:
            phrases.append(phrase)
    return sorted(phrases, key=len, reverse=True)


def _is_location_question(question: str, intent: str | None = None) -> bool:
    if intent == "location_lookup":
        return True
    return any(marker in str(question or "") for marker in LOCATION_MARKERS)


def _has_location_fields(text: str) -> bool:
    lowered = str(text or "").lower()
    return any(marker in lowered for marker in LOCATION_FIELD_MARKERS)


def _ngrams(value: str, size: int) -> set[str]:
    if len(value) < size:
        return set()
    return {value[index:index + size] for index in range(len(value) - size + 1)}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text or "").lower()


def _dedupe_key(text: str) -> str:
    normalized = _normalize_text(text)
    return normalized[:800]


def _tokenize(text: str) -> dict[str, Set[str]]:
    if not text:
        return {"latin": set(), "han_chars": set(), "han_bigrams": set(), "han_trigrams": set()}

    lower = text.lower()
    latin = {token for token in re.findall(r"[a-z0-9_]+", lower) if len(token) >= 2}
    han_chars = [char for char in text if "\u4e00" <= char <= "\u9fff"]
    han_text = "".join(han_chars)
    return {
        "latin": latin,
        "han_chars": set(han_chars),
        "han_bigrams": _ngrams(han_text, 2),
        "han_trigrams": _ngrams(han_text, 3),
    }


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    numerator = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(value) * float(value) for value in left))
    right_norm = math.sqrt(sum(float(value) * float(value) for value in right))
    if left_norm <= 0 or right_norm <= 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def _score_chunk(
    question: str,
    question_tokens: dict[str, Set[str]],
    chunk_text: str,
    *,
    intent: str | None = None,
    places: list[str] | None = None,
    need_fields: list[str] | None = None,
) -> tuple[float, dict]:
    if not chunk_text:
        return 0.0, {}
    chunk_tokens = _tokenize(chunk_text)

    phrases = _query_phrases(question)
    for place in places or []:
        if place and place not in phrases:
            phrases.insert(0, place)

    phrase_matches = [phrase for phrase in phrases if len(phrase) >= 2 and phrase in chunk_text]
    field_matches = [field for field in need_fields or [] if field and field.lower() in chunk_text.lower()]
    latin_matches = question_tokens["latin"].intersection(chunk_tokens["latin"])
    trigram_matches = question_tokens["han_trigrams"].intersection(chunk_tokens["han_trigrams"])
    bigram_matches = question_tokens["han_bigrams"].intersection(chunk_tokens["han_bigrams"])
    char_matches = question_tokens["han_chars"].intersection(chunk_tokens["han_chars"])

    strong_match_count = len(phrase_matches) + len(trigram_matches) + len(bigram_matches) + len(latin_matches)
    if strong_match_count <= 0 and not field_matches:
        return 0.0, {}

    raw_score = (
        len(phrase_matches) * 4.0
        + len(field_matches) * 1.2
        + len(trigram_matches) * 1.8
        + len(bigram_matches) * 1.0
        + len(latin_matches) * 0.8
        + min(len(char_matches), 4) * 0.08
    )
    if _is_location_question(question, intent) and phrase_matches and _has_location_fields(chunk_text):
        raw_score += 4.0
    chunk_complexity = (
        len(chunk_tokens["han_trigrams"])
        + len(chunk_tokens["han_bigrams"])
        + len(chunk_tokens["latin"])
    )
    normalized_score = raw_score / math.sqrt(max(20, chunk_complexity))
    detail = {
        "phrases": sorted(phrase_matches, key=len, reverse=True)[:8],
        "fields": field_matches[:8],
        "trigrams": sorted(trigram_matches)[:8],
        "bigrams": sorted(bigram_matches)[:8],
        "latin": sorted(latin_matches)[:8],
        "lexical_score": round(normalized_score, 4),
    }
    return normalized_score, detail


def _query_embedding(question: str) -> list[float]:
    try:
        embeddings = embed_texts([question])
    except Exception:
        return []
    return embeddings[0] if embeddings else []


def _parent_context(text: str, parent_text: str) -> str:
    parent = str(parent_text or "").strip()
    child = str(text or "").strip()
    if not parent:
        return child
    if len(parent) <= settings.qa_parent_context_chars:
        return parent
    if child and child in parent:
        center = parent.find(child) + len(child) // 2
        half = settings.qa_parent_context_chars // 2
        start = max(0, center - half)
        end = min(len(parent), start + settings.qa_parent_context_chars)
        return parent[start:end].strip()
    return parent[: settings.qa_parent_context_chars].strip()


def _entity_hits(chunk: Dict, entity_terms: list[str]) -> list[str]:
    haystack = " ".join(
        [
            str(chunk.get("text") or ""),
            str(chunk.get("parent_text") or ""),
            str(chunk.get("section_title") or ""),
        ]
    )
    return [term for term in entity_terms if term and term in haystack]


def retrieve_top_chunks(
    question: str,
    chunks: List[Dict],
    top_k: int = 3,
    *,
    entity_terms: list[str] | None = None,
    retrieval_query: str | None = None,
    intent: str | None = None,
    places: list[str] | None = None,
    need_fields: list[str] | None = None,
) -> List[Dict]:
    retrieval_text = str(retrieval_query or question or "")
    question_tokens = _tokenize(retrieval_text)
    question_embedding = _query_embedding(retrieval_text)
    constrained_entities = [str(item).strip() for item in (entity_terms or []) if str(item).strip()]
    place_terms = [str(item).strip() for item in (places or []) if str(item).strip()]
    for place in place_terms:
        if place not in constrained_entities:
            constrained_entities.append(place)

    deduped: dict[str, Dict] = {}
    for chunk in chunks:
        text = str(chunk.get("text") or "")
        embedding_text = str(chunk.get("embedding_text") or text)
        lexical_score, detail = _score_chunk(
            retrieval_text,
            question_tokens,
            text,
            intent=intent,
            places=place_terms,
            need_fields=need_fields or [],
        )
        raw_vector_score = _cosine_similarity(question_embedding, chunk.get("embedding") or [])
        matched_entities = _entity_hits(chunk, constrained_entities)
        entity_filter_pass = not constrained_entities or bool(matched_entities)
        vector_score = raw_vector_score if entity_filter_pass else raw_vector_score * 0.25
        combined_score = (
            lexical_score * settings.qa_lexical_weight
            + vector_score * settings.qa_vector_weight
        )
        if _is_location_question(question, intent) and matched_entities and _has_location_fields(text):
            combined_score += 0.18
        if lexical_score <= 0 and vector_score <= 0:
            continue
        if combined_score < settings.qa_min_score:
            continue
        scored_chunk = {
            "lexical_score": lexical_score,
            "vector_score": vector_score,
            "score": combined_score,
            "matched_terms": {
                **detail,
                "entity_terms": matched_entities[:8],
                "vector_score": round(vector_score, 4),
                "raw_vector_score": round(raw_vector_score, 4),
                "combined_score": round(combined_score, 4),
                "retrieval_query": retrieval_text,
            },
            "entity_filter_pass": entity_filter_pass,
            "raw_vector_score": raw_vector_score,
            "embedding_text": embedding_text,
            "context_text": _parent_context(text, str(chunk.get("parent_text") or "")),
            **chunk,
        }
        key = _dedupe_key(str(chunk.get("parent_text") or text))
        existing = deduped.get(key)
        if existing is None or combined_score > float(existing.get("score", 0.0)):
            deduped[key] = scored_chunk

    scored = list(deduped.values())
    scored.sort(key=lambda item: item.get("score", 0), reverse=True)
    return scored[:max(1, top_k)]
