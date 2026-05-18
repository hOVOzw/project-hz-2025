import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.llm import OllamaClient, OllamaClientError


VALID_INTENTS = {
    "location_lookup",
    "fact_lookup",
    "guide_explain",
    "route_plan",
    "compare",
    "unknown",
}

VALID_FIELDS = {
    "name",
    "address",
    "district",
    "city",
    "longitude",
    "latitude",
    "tel",
    "type",
    "intro",
}

LOCATION_MARKERS = (
    "在哪",
    "在哪里",
    "位置",
    "地址",
    "坐标",
    "经度",
    "纬度",
    "怎么去",
    "位于",
)


@dataclass(frozen=True)
class QueryUnderstanding:
    intent: str
    places: tuple[str, ...]
    need_fields: tuple[str, ...]
    rewritten_query: str
    source: str = "fallback"

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "places": list(self.places),
            "need_fields": list(self.need_fields),
            "rewritten_query": self.rewritten_query,
            "source": self.source,
        }


def understand_query(question: str) -> QueryUnderstanding:
    fallback = fallback_understanding(question)
    if not settings.query_understanding_enabled:
        return fallback

    try:
        raw = OllamaClient(model=settings.query_understanding_model).generate(
            _build_understanding_prompt(question),
            system=(
                "你是文旅问答的查询理解器。只输出 JSON 对象，不要输出 Markdown。"
                "字段必须包含 intent、places、need_fields、rewritten_query。"
            ),
            think=settings.query_understanding_think,
        )
    except OllamaClientError:
        return fallback

    parsed = _parse_json_object(raw)
    if not parsed:
        return fallback
    result = _coerce_understanding(parsed, question)
    return result if result else fallback


def fallback_understanding(question: str) -> QueryUnderstanding:
    text = str(question or "").strip()
    is_location = any(marker in text for marker in LOCATION_MARKERS)
    places = _dedupe(_extract_place_candidates(text))
    need_fields = ("address", "district", "city", "longitude", "latitude") if is_location else ()
    intent = "location_lookup" if is_location else "fact_lookup"
    rewritten_parts = [*places, *need_fields]
    rewritten_query = " ".join(rewritten_parts) if rewritten_parts else text
    return QueryUnderstanding(
        intent=intent,
        places=tuple(places),
        need_fields=need_fields,
        rewritten_query=rewritten_query,
        source="fallback",
    )


def _build_understanding_prompt(question: str) -> str:
    return f"""请分析用户文旅问题，并输出 JSON。

可选 intent:
- location_lookup
- fact_lookup
- guide_explain
- route_plan
- compare
- unknown

字段要求:
- places: 用户提到的景点、地点、人物、城市或文化对象名称
- need_fields: 需要检索的字段，可选 name/address/district/city/longitude/latitude/tel/type/intro
- rewritten_query: 适合知识库检索的简短中文查询

用户问题:
{question}
"""


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    text = str(raw or "").strip()
    if not text:
        return None
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S | re.I)
    if fence_match:
        text = fence_match.group(1).strip()
    elif "{" in text and "}" in text:
        text = text[text.find("{"): text.rfind("}") + 1]
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _coerce_understanding(value: dict[str, Any], question: str) -> QueryUnderstanding | None:
    intent = str(value.get("intent") or "").strip()
    if intent not in VALID_INTENTS:
        intent = fallback_understanding(question).intent

    raw_places = value.get("places") or []
    places = _dedupe(
        str(item).strip()
        for item in raw_places
        if isinstance(item, (str, int, float)) and str(item).strip()
    )
    if not places:
        places = _dedupe(_extract_place_candidates(question))

    raw_fields = value.get("need_fields") or []
    need_fields = _dedupe(
        str(item).strip()
        for item in raw_fields
        if isinstance(item, str) and str(item).strip() in VALID_FIELDS
    )
    if intent == "location_lookup" and not need_fields:
        need_fields = ["address", "district", "city", "longitude", "latitude"]

    rewritten_query = str(value.get("rewritten_query") or "").strip()
    if not rewritten_query:
        rewritten_query = " ".join([*places, *need_fields]) or str(question or "").strip()

    return QueryUnderstanding(
        intent=intent,
        places=tuple(places[:8]),
        need_fields=tuple(need_fields[:8]),
        rewritten_query=rewritten_query[:120],
        source="llm",
    )


def _extract_place_candidates(question: str) -> list[str]:
    text = str(question or "")
    for marker in LOCATION_MARKERS:
        text = text.replace(marker, " ")
    text = re.sub(r"[，。？！、；;:\s]+", " ", text)
    candidates = re.findall(r"[\u4e00-\u9fffA-Za-z0-9（）()·]{2,}", text)
    stopwords = {
        "请介绍",
        "介绍一下",
        "帮我",
        "规划",
        "路线",
        "位置",
        "地址",
        "坐标",
        "经度",
        "纬度",
    }
    return [item.strip("（）()") for item in candidates if item.strip("（）()") not in stopwords]


def _dedupe(values) -> list[str]:
    deduped: list[str] = []
    for raw in values:
        value = str(raw or "").strip()
        if value and value not in deduped:
            deduped.append(value)
    return deduped
