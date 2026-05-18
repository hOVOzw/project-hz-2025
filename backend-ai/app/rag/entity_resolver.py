import re


ENTITY_ALIAS_GROUPS: dict[str, list[str]] = {
    "苏轼": ["苏东坡", "东坡居士", "苏子瞻"],
    "白居易": ["白乐天", "香山居士"],
    "岳飞": ["岳武穆"],
    "西湖": ["西子湖", "钱塘湖"],
    "杭州": ["临安", "钱塘"],
    "雷峰塔": ["皇妃塔"],
    "灵隐寺": ["云林禅寺"],
}

RELATION_ALIAS_GROUPS: dict[str, list[str]] = {
    "位于": ["坐落于", "坐落在", "地处", "位在"],
    "始建于": ["建于", "修建于", "创建于", "始建在"],
    "修建者": ["建造者", "创建者", "主持修建", "修筑者"],
    "相关人物": ["有关人物", "关联人物", "相关人", "有关人"],
    "发生于": ["发生在", "出现于"],
}


def extract_query_entities(question: str, limit: int = 4) -> list[str]:
    text = str(question or "").strip()
    if not text:
        return []

    candidates: list[str] = []
    normalized_text = text
    cleanup_tokens = (
        "有什么关系",
        "有哪些",
        "为什么",
        "怎么样",
        "介绍一下",
        "是什么",
        "在哪里",
        "成为",
        "关系",
    )
    for token in cleanup_tokens:
        normalized_text = normalized_text.replace(token, " ")

    quoted = re.findall("[\u201c\u201d\"']([^\u201c\u201d\"']{2,12})[\u201c\u201d\"']", text)
    for item in quoted:
        _append_unique(candidates, item)

    split_parts = re.split(r"[和与及、，。！？\s]", normalized_text)
    for item in split_parts:
        normalized = item.strip()
        if 2 <= len(normalized) <= 8 and not _looks_like_question_phrase(normalized):
            _append_unique(candidates, normalized)

    han_phrases = re.findall(r"[\u4e00-\u9fff]{2,8}", normalized_text)
    stop_suffixes = ("有什么", "为什么", "怎么样", "介绍一下", "是什么", "在哪里")
    for phrase in sorted(han_phrases, key=len, reverse=True):
        normalized = phrase.strip()
        if any(joiner in normalized for joiner in ("和", "与", "及")):
            continue
        if _looks_like_question_phrase(normalized) or any(normalized.endswith(suffix) for suffix in stop_suffixes):
            continue
        if normalized in {"什么关系", "历史文化", "世界遗产", "文化信息", "重要景点"}:
            continue
        _append_unique(candidates, normalized)

    refined: list[str] = []
    for item in candidates:
        if any(item != existing and item in existing for existing in refined):
            continue
        if any(existing != item and existing in item for existing in refined):
            refined = [existing for existing in refined if existing not in item]
        refined.append(item)

    return refined[: max(1, limit)]


def resolve_query_entities(values: list[str], limit: int | None = None) -> list[dict[str, str]]:
    resolved_entities: list[dict[str, str]] = []
    seen_resolved: set[str] = set()

    for raw_value in values:
        query = str(raw_value or "").strip()
        if not query:
            continue
        normalized_query = normalize_entity_name(query)
        if not normalized_query:
            continue

        canonical_name = _CANONICAL_BY_NORMALIZED.get(normalized_query, query)
        match_source = "alias" if canonical_name != query else "canonical"
        canonical_name = _DISPLAY_CANONICAL_NAME.get(normalize_entity_name(canonical_name), canonical_name)
        if canonical_name in seen_resolved:
            continue
        seen_resolved.add(canonical_name)
        resolved_entities.append(
            {
                "query": query,
                "normalized_query": normalized_query,
                "resolved": canonical_name,
                "match_source": match_source,
            }
        )
        if limit is not None and len(resolved_entities) >= max(1, limit):
            break

    return resolved_entities


def resolve_entity_value(value: str) -> dict[str, str]:
    query = str(value or "").strip()
    normalized_query = normalize_entity_name(query)
    canonical_name = _CANONICAL_BY_NORMALIZED.get(normalized_query, query)
    canonical_name = _DISPLAY_CANONICAL_NAME.get(normalize_entity_name(canonical_name), canonical_name)
    return {
        "query": query,
        "normalized_query": normalized_query,
        "resolved": canonical_name,
        "match_source": "alias" if canonical_name != query else "canonical",
    }


def normalize_relation_type(value: str) -> dict[str, str]:
    query = str(value or "").strip()
    normalized_query = normalize_relation_name(query)
    canonical_name = _RELATION_CANONICAL_BY_NORMALIZED.get(normalized_query, query)
    canonical_name = _RELATION_DISPLAY_CANONICAL.get(normalize_relation_name(canonical_name), canonical_name)
    return {
        "query": query,
        "normalized_query": normalized_query,
        "resolved": canonical_name,
        "match_source": "alias" if canonical_name != query else "canonical",
    }


def build_entity_resolution_terms(resolved_entities: list[dict[str, str]]) -> list[str]:
    terms: list[str] = []
    for item in resolved_entities:
        for value in (item.get("query"), item.get("resolved")):
            text = str(value or "").strip()
            if text and text not in terms:
                terms.append(text)
    return terms


def normalize_graph_payload(
    entities: list[dict] | None,
    relations: list[dict] | None,
    knowledge_path: list[str] | None,
) -> tuple[list[dict], list[dict], list[str]]:
    normalized_entities: list[dict] = []
    normalized_relations: list[dict] = []
    normalized_paths: list[str] = []
    seen_entities: set[tuple[str, str]] = set()
    seen_relations: set[tuple[str, str, str]] = set()
    seen_paths: set[str] = set()

    for entity in entities or []:
        name = str(entity.get("name") or "").strip()
        entity_type = str(entity.get("type") or "").strip()
        resolved = resolve_entity_value(name)
        canonical_name = str(resolved.get("resolved") or "").strip()
        if not canonical_name:
            continue
        key = (canonical_name, entity_type)
        if key in seen_entities:
            continue
        seen_entities.add(key)
        normalized_entity = dict(entity)
        normalized_entity["name"] = canonical_name
        normalized_entity["match_source"] = resolved.get("match_source")
        if resolved.get("query") and resolved.get("query") != canonical_name:
            normalized_entity["original_name"] = resolved.get("query")
        normalized_entities.append(normalized_entity)

    for relation in relations or []:
        source = resolve_entity_value(str(relation.get("from") or "").strip())
        target = resolve_entity_value(str(relation.get("to") or "").strip())
        relation_type_resolved = normalize_relation_type(str(relation.get("type") or "").strip())
        relation_type = str(relation_type_resolved.get("resolved") or "").strip()
        from_name = str(source.get("resolved") or "").strip()
        to_name = str(target.get("resolved") or "").strip()
        if not from_name or not to_name or not relation_type:
            continue
        key = (from_name, relation_type, to_name)
        if key in seen_relations:
            continue
        seen_relations.add(key)
        normalized_relation = dict(relation)
        normalized_relation["from"] = from_name
        normalized_relation["type"] = relation_type
        normalized_relation["to"] = to_name
        normalized_relation["from_match_source"] = source.get("match_source")
        normalized_relation["type_match_source"] = relation_type_resolved.get("match_source")
        normalized_relation["to_match_source"] = target.get("match_source")
        if source.get("query") and source.get("query") != from_name:
            normalized_relation["from_original"] = source.get("query")
        if relation_type_resolved.get("query") and relation_type_resolved.get("query") != relation_type:
            normalized_relation["original_type"] = relation_type_resolved.get("query")
        if target.get("query") and target.get("query") != to_name:
            normalized_relation["to_original"] = target.get("query")
        normalized_relations.append(normalized_relation)

    for item in knowledge_path or []:
        path = str(item or "").strip()
        if not path:
            continue
        normalized_path = path
        for resolved in sorted(
            [resolve_entity_value(token) for token in re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,12}", path)],
            key=lambda entry: len(str(entry.get("query") or "")),
            reverse=True,
        ):
            raw_name = str(resolved.get("query") or "").strip()
            canonical_name = str(resolved.get("resolved") or "").strip()
            if raw_name and canonical_name and raw_name != canonical_name:
                normalized_path = normalized_path.replace(raw_name, canonical_name)
        for relation_resolved in sorted(
            [normalize_relation_type(token) for token in re.findall(r"[\u4e00-\u9fff]{2,8}", path)],
            key=lambda entry: len(str(entry.get("query") or "")),
            reverse=True,
        ):
            raw_relation = str(relation_resolved.get("query") or "").strip()
            canonical_relation = str(relation_resolved.get("resolved") or "").strip()
            if raw_relation and canonical_relation and raw_relation != canonical_relation:
                normalized_path = normalized_path.replace(raw_relation, canonical_relation)
        if normalized_path in seen_paths:
            continue
        seen_paths.add(normalized_path)
        normalized_paths.append(normalized_path)

    return normalized_entities, normalized_relations, normalized_paths


def normalize_entity_name(value: str) -> str:
    text = str(value or "").strip()
    text = re.sub(r"[“”\"‘’《》「」（）()·\s]+", "", text)
    return text.lower()


def normalize_relation_name(value: str) -> str:
    text = str(value or "").strip()
    text = re.sub(r"[“”\"‘’《》「」（）()·\s]+", "", text)
    return text.lower()


def _append_unique(items: list[str], value: str) -> None:
    text = str(value or "").strip()
    if len(text) < 2:
        return
    if text not in items:
        items.append(text)


def _looks_like_question_phrase(text: str) -> bool:
    tokens = ("什么", "为何", "为什么", "如何", "哪些", "哪里", "多少", "关系", "介绍", "成为")
    return any(token in text for token in tokens)


def _build_alias_index() -> tuple[dict[str, str], dict[str, str]]:
    alias_to_canonical: dict[str, str] = {}
    canonical_display: dict[str, str] = {}
    for canonical_name, aliases in ENTITY_ALIAS_GROUPS.items():
        normalized_canonical = normalize_entity_name(canonical_name)
        alias_to_canonical[normalized_canonical] = canonical_name
        canonical_display[normalized_canonical] = canonical_name
        for alias in aliases:
            normalized_alias = normalize_entity_name(alias)
            alias_to_canonical[normalized_alias] = canonical_name
            canonical_display[normalize_entity_name(canonical_name)] = canonical_name
    return alias_to_canonical, canonical_display


def _build_relation_alias_index() -> tuple[dict[str, str], dict[str, str]]:
    alias_to_canonical: dict[str, str] = {}
    canonical_display: dict[str, str] = {}
    for canonical_name, aliases in RELATION_ALIAS_GROUPS.items():
        normalized_canonical = normalize_relation_name(canonical_name)
        alias_to_canonical[normalized_canonical] = canonical_name
        canonical_display[normalized_canonical] = canonical_name
        for alias in aliases:
            normalized_alias = normalize_relation_name(alias)
            alias_to_canonical[normalized_alias] = canonical_name
    return alias_to_canonical, canonical_display


_CANONICAL_BY_NORMALIZED, _DISPLAY_CANONICAL_NAME = _build_alias_index()
_RELATION_CANONICAL_BY_NORMALIZED, _RELATION_DISPLAY_CANONICAL = _build_relation_alias_index()
