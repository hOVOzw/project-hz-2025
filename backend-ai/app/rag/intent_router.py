"""基于规则匹配的意图路由，根据用户问题中的关键词判断检索策略。"""

from dataclasses import dataclass, field
from typing import List


class Intent:
    NO_RETRIEVAL = "no_retrieval"
    FACTUAL_QA = "factual_qa"
    RECOMMENDATION = "recommendation"
    TRAVEL_PLAN = "travel_plan"
    RELATION_REASONING = "relation_reasoning"
    GLOBAL_SUMMARY = "global_summary"


# Keywords that trigger each intent type (checked in priority order)
_INTENT_SIGNALS: list[tuple[str, str, List[str]]] = [
    # (intent, [high-priority keywords], [low-priority keywords])
    (Intent.GLOBAL_SUMMARY,
     ["整体", "总结", "特点", "特色", "概况", "概述", "综合"],
     []),
    (Intent.TRAVEL_PLAN,
     ["路线", "一日游", "半日游", "行程", "规划", "怎么走", "游览顺序", "安排", "攻略"],
     []),
    (Intent.RELATION_REASONING,
     ["关系", "附近有", "距离", "相邻", "属于", "包含"],
     ["附近", "周边", "旁边", "挨着", "离"]),
    (Intent.RECOMMENDATION,
     ["推荐", "适合", "好玩", "好吃", "值得去", "必去", "热门"],
     ["最好的", "排名", "榜单"]),
    (Intent.FACTUAL_QA,
     ["在哪", "在哪里", "位置", "地址", "是什么", "有哪些", "门票", "开放时间",
      "是谁", "什么时候", "多少钱", "怎么去", "电话", "票价"],
     []),
]

# Pure chat / no-retrieval signals
_NO_RETRIEVAL_SIGNALS = {"你好", "谢谢", "再见", "你是谁", "在吗", "嗨", "hello", "hi",
                         "早上好", "晚上好", "下午好", "晚安", "拜拜", "好的", "嗯", "ok",
                         "你是谁", "你叫什么", "介绍一下自己", "你能做什么"}


@dataclass
class IntentResult:
    intent: str
    confidence: float = 1.0
    matched_keywords: List[str] = field(default_factory=list)


def route_intent(question: str) -> IntentResult:
    """Determine the question's intent and return routing decision."""
    q = str(question or "").strip().lower()
    if not q:
        return IntentResult(intent=Intent.NO_RETRIEVAL, confidence=1.0)

    # Check pure chat
    if q in _NO_RETRIEVAL_SIGNALS or len(q) <= 2:
        return IntentResult(intent=Intent.NO_RETRIEVAL, confidence=1.0,
                           matched_keywords=[q])

    # Check intent signals in priority order
    for intent, high_kw, low_kw in _INTENT_SIGNALS:
        matched = [kw for kw in high_kw if kw in q]
        if matched:
            return IntentResult(intent=intent, confidence=0.9,
                               matched_keywords=matched)
        matched_low = [kw for kw in low_kw if kw in q]
        if matched_low:
            return IntentResult(intent=intent, confidence=0.6,
                               matched_keywords=matched_low)

    # Default: factual QA
    return IntentResult(intent=Intent.FACTUAL_QA, confidence=0.5)


def retrievers_for_intent(intent: str) -> dict[str, bool]:
    """Return which retrievers to invoke for a given intent."""
    mapping = {
        Intent.NO_RETRIEVAL:     {"bm25": False, "vector": False, "entity": False, "relation": False, "community": False},
        Intent.FACTUAL_QA:       {"bm25": True,  "vector": True,  "entity": True,  "relation": True,  "community": False},
        Intent.RECOMMENDATION:   {"bm25": False, "vector": True,  "entity": True,  "relation": True,  "community": True},
        Intent.TRAVEL_PLAN:      {"bm25": True,  "vector": True,  "entity": True,  "relation": True,  "community": True},
        Intent.RELATION_REASONING: {"bm25": False, "vector": False, "entity": True,  "relation": True,  "community": False},
        Intent.GLOBAL_SUMMARY:   {"bm25": False, "vector": True,  "entity": False, "relation": False, "community": True},
    }
    return mapping.get(intent, mapping[Intent.FACTUAL_QA])


def intent_weights(intent: str) -> dict[str, float]:
    """Return per-channel RRF weights for evidence fusion."""
    base = {
        "kb_bm25": 1.0,
        "kb_vector": 1.0,
        "graph_entity": 1.1,
        "graph_relation": 1.2,
        "graph_community": 1.0,
    }
    if intent == Intent.FACTUAL_QA:
        base["kb_bm25"] = 1.3
    elif intent == Intent.RELATION_REASONING:
        base["graph_relation"] = 1.5
    elif intent == Intent.TRAVEL_PLAN:
        base["graph_community"] = 1.3
    elif intent == Intent.RECOMMENDATION:
        base["graph_entity"] = 1.2
        base["graph_community"] = 1.1
    return base
