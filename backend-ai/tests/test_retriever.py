from app.rag.retriever import retrieve_top_chunks


def test_retrieve_top_chunks_returns_parent_context_from_child_hit(monkeypatch):
    monkeypatch.setattr("app.rag.retriever.embed_texts", lambda texts: [[1.0, 0.0, 0.0]])
    chunks = [
        {
            "chunk_id": "11-1",
            "parent_id": "11-parent-1",
            "doc_id": 11,
            "page": 3,
            "text": "苏东坡参与西湖治理。",
            "parent_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            "embedding": [1.0, 0.0, 0.0],
            "section_title": "西湖人物",
        },
        {
            "chunk_id": "11-2",
            "parent_id": "11-parent-2",
            "doc_id": 11,
            "page": 4,
            "text": "灵隐寺以佛教文化闻名。",
            "parent_text": "灵隐寺以佛教文化闻名。",
            "embedding": [0.0, 1.0, 0.0],
            "section_title": "寺院文化",
        },
    ]

    results = retrieve_top_chunks("苏东坡和西湖有什么关系", chunks, top_k=2)

    assert len(results) == 1
    assert results[0]["chunk_id"] == "11-1"
    assert "苏堤" in results[0]["context_text"]
    assert results[0]["vector_score"] > 0.9


def test_retrieve_top_chunks_applies_entity_constrained_vector_filter(monkeypatch):
    monkeypatch.setattr(
        "app.rag.retriever.embed_texts",
        lambda texts: [[1.0, 0.0, 0.0]],
    )
    chunks = [
        {
            "chunk_id": "11-1",
            "parent_id": "11-parent-1",
            "doc_id": 11,
            "page": 3,
            "text": "苏东坡参与西湖治理。",
            "parent_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            "embedding": [0.8, 0.2, 0.0],
            "section_title": "西湖人物",
        },
        {
            "chunk_id": "11-2",
            "parent_id": "11-parent-2",
            "doc_id": 11,
            "page": 4,
            "text": "该遗址具有重要文化价值。",
            "parent_text": "该遗址具有重要文化价值。",
            "embedding": [1.0, 0.0, 0.0],
            "section_title": "遗址价值",
        },
    ]

    results = retrieve_top_chunks(
        "苏东坡和西湖有什么关系",
        chunks,
        top_k=2,
        entity_terms=["苏东坡", "苏轼", "西湖"],
    )

    assert results[0]["chunk_id"] == "11-1"
    assert results[0]["entity_filter_pass"] is True
    assert len(results) == 1
    assert "苏东坡" in results[0]["matched_terms"]["entity_terms"]
