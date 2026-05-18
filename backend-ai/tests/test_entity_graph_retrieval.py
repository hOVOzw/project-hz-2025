from app.rag.entity_resolver import resolve_query_entities
from app.rag.graph_retriever import build_graph_context


def test_resolve_query_entities_maps_alias_to_canonical():
    resolved = resolve_query_entities(["苏东坡", "西湖"])

    assert resolved[0]["query"] == "苏东坡"
    assert resolved[0]["resolved"] == "苏轼"
    assert resolved[0]["match_source"] == "alias"
    assert resolved[1]["resolved"] == "西湖"


def test_build_graph_context_queries_canonical_entity_names():
    calls: list[str] = []

    def _fake_query_graph(query: str) -> dict:
        calls.append(query)
        if query == "苏轼":
            return {
                "status": "ok",
                "query": query,
                "entities": [{"id": "1", "name": "苏轼", "type": "人物"}],
                "relations": [{"from": "苏轼", "type": "相关人物", "to": "西湖"}],
                "knowledge_path": ["苏轼 -> 西湖"],
            }
        if query == "西湖":
            return {
                "status": "ok",
                "query": query,
                "entities": [{"id": "2", "name": "西湖", "type": "景点"}],
                "relations": [{"from": "西湖", "type": "位于", "to": "杭州"}],
                "knowledge_path": ["西湖 -> 杭州"],
            }
        return {"status": "ok", "query": query, "entities": [], "relations": [], "knowledge_path": []}

    context = build_graph_context("苏东坡和西湖有什么关系", query_graph_fn=_fake_query_graph)

    assert "苏东坡" in context["query_entities"]
    assert context["resolved_entities"][0]["resolved"] == "苏轼"
    assert {item["name"] for item in context["entities"]} == {"苏轼", "西湖"}
    assert len(context["relations"]) == 2
    assert "苏轼" in calls and "西湖" in calls


def test_build_graph_context_normalizes_graph_return_entities():
    def _fake_query_graph(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "entities": [
                {"id": "1", "name": "苏东坡", "type": "人物"},
                {"id": "2", "name": "苏轼", "type": "人物"},
                {"id": "3", "name": "西湖", "type": "景点"},
            ],
            "relations": [
                {"from": "苏东坡", "type": "相关人物", "to": "西湖"},
                {"from": "苏轼", "type": "修建者", "to": "苏堤"},
            ],
            "knowledge_path": ["苏东坡 -> 西湖", "苏轼 -> 苏堤"],
        }

    context = build_graph_context("苏东坡和西湖有什么关系", query_graph_fn=_fake_query_graph)

    assert {item["name"] for item in context["entities"]} == {"苏轼", "西湖"}
    assert any(
        item["from"] == "苏轼" and item["type"] == "相关人物" and item["to"] == "西湖"
        for item in context["relations"]
    )
    assert "苏轼 -> 西湖" in context["knowledge_path"]
    assert "苏东坡 -> 西湖" not in context["knowledge_path"]


def test_build_graph_context_normalizes_relation_types():
    def _fake_query_graph(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "entities": [{"id": "1", "name": "雷峰塔", "type": "景点"}],
            "relations": [
                {"from": "雷峰塔", "type": "坐落于", "to": "杭州"},
                {"from": "雷峰塔", "type": "建于", "to": "北宋"},
                {"from": "雷峰塔", "type": "有关人物", "to": "白娘子"},
            ],
            "knowledge_path": [],
        }

    context = build_graph_context("雷峰塔有哪些历史文化信息", query_graph_fn=_fake_query_graph)

    assert any(item["type"] == "位于" for item in context["relations"])
    assert any(item["type"] == "始建于" for item in context["relations"])
    assert any(item["type"] == "相关人物" for item in context["relations"])
    assert any(item.get("original_type") == "坐落于" for item in context["relations"])


def test_rerank_matches_with_entities_boosts_entity_hit():
    matches = [
        {
            "doc_id": 11,
            "chunk_id": "11-1",
            "parent_id": "11-parent-1",
            "page": 3,
            "text": "西湖是著名湖泊。",
            "parent_text": "西湖是著名湖泊。",
            "section_title": "西湖概况",
            "score": 0.62,
            "lexical_score": 0.61,
            "vector_score": 0.63,
        },
        {
            "doc_id": 11,
            "chunk_id": "11-2",
            "parent_id": "11-parent-2",
            "page": 4,
            "text": "苏东坡参与西湖治理并留下苏堤。",
            "parent_text": "苏东坡参与西湖治理并留下苏堤。",
            "section_title": "西湖人物",
            "score": 0.6,
            "lexical_score": 0.58,
            "vector_score": 0.62,
        },
    ]

    reranked = rerank_matches_with_entities(
        matches,
        resolved_entities=["苏东坡", "西湖"],
        graph_context={"relations": [{"from": "苏东坡", "type": "相关人物", "to": "西湖"}]},
    )

    assert reranked[0]["chunk_id"] == "11-2"
    assert reranked[0]["entity_score"] > reranked[1]["entity_score"]
    assert reranked[0]["graph_score"] >= reranked[1]["graph_score"]
