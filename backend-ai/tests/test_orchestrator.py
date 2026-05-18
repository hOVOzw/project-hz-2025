from app.rag.orchestrator import answer_question


class _FakeOllamaClient:
    def generate(self, prompt: str, *, system: str | None = None) -> str:
        assert "知识库证据" in prompt
        assert "规范化提示" in prompt
        assert system is not None
        return "结论：苏东坡与西湖治理关系密切。"


def test_answer_question_returns_explainable_payload(monkeypatch):
    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.91,
                "lexical_score": 0.88,
                "vector_score": 0.95,
                "matched_terms": {"phrases": ["苏东坡", "西湖"]},
                "text": "苏东坡参与西湖治理。",
                "context_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {
            "query_entities": ["苏东坡", "西湖"],
            "entities": [{"name": "苏东坡", "type": "人物"}],
            "relations": [{"from": "苏东坡", "type": "相关人物", "to": "西湖"}],
            "knowledge_path": ["苏东坡 -> 西湖"],
        },
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _FakeOllamaClient)

    payload = answer_question("苏东坡和西湖有什么关系")

    assert payload["answer"].startswith("结论")
    assert payload["sources"][0]["parent_id"] == "11-parent-1"
    assert payload["sources"][0]["section_title"] == "西湖人物"
    assert "question:苏东坡和西湖有什么关系" in payload["knowledge_path"][0]
    assert "苏东坡 -> 西湖" in payload["knowledge_path"][1]
    assert payload["normalization"] == []


def test_answer_question_refuses_when_evidence_is_too_weak(monkeypatch):
    called = {"value": False}

    class _ShouldNotCallOllamaClient:
        def generate(self, prompt: str, *, system: str | None = None) -> str:
            called["value"] = True
            return "不应该调用模型"

    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.08,
                "lexical_score": 0.06,
                "vector_score": 0.1,
                "matched_terms": {"phrases": ["西湖"]},
                "text": "西湖是著名景点。",
                "context_text": "西湖是著名景点。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {"query_entities": ["西湖"], "entities": [], "relations": [], "knowledge_path": []},
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _ShouldNotCallOllamaClient)

    payload = answer_question("西湖为什么成为世界遗产")

    assert called["value"] is False
    assert "证据不足" in payload["answer"]
    assert payload["sources"][0]["score"] > 0.08
    assert payload["sources"][0]["entity_score"] > 0


def test_answer_question_normalizes_model_output(monkeypatch):
    class _PlainOllamaClient:
        def generate(self, prompt: str, *, system: str | None = None) -> str:
            return "苏东坡参与治理西湖，并留下苏堤。"

    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.91,
                "lexical_score": 0.88,
                "vector_score": 0.95,
                "matched_terms": {"phrases": ["苏东坡", "西湖"]},
                "text": "苏东坡参与西湖治理。",
                "context_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {
            "query_entities": ["苏东坡", "西湖"],
            "entities": [{"name": "苏东坡", "type": "人物"}],
            "relations": [{"from": "苏东坡", "type": "相关人物", "to": "西湖"}],
            "knowledge_path": ["苏东坡 -> 西湖"],
        },
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _PlainOllamaClient)

    payload = answer_question("苏东坡和西湖有什么关系")

    assert payload["answer"].startswith("结论：")
    assert "依据：" in payload["answer"]


def test_answer_question_prompt_includes_normalized_entities_and_relations(monkeypatch):
    captured: dict[str, str] = {}

    class _CaptureOllamaClient:
        def generate(self, prompt: str, *, system: str | None = None) -> str:
            captured["prompt"] = prompt
            return "结论：苏轼与西湖关系密切。"

    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.91,
                "lexical_score": 0.88,
                "vector_score": 0.95,
                "matched_terms": {"phrases": ["苏东坡", "西湖"]},
                "text": "苏东坡参与西湖治理。",
                "context_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {
            "query_entities": ["苏东坡", "西湖"],
            "resolved_entities": [
                {"query": "苏东坡", "resolved": "苏轼", "match_source": "alias"},
                {"query": "西湖", "resolved": "西湖", "match_source": "canonical"},
            ],
            "entities": [
                {"name": "苏轼", "type": "人物", "original_name": "苏东坡", "match_source": "alias"},
                {"name": "西湖", "type": "景点"},
            ],
            "relations": [
                {
                    "from": "苏轼",
                    "type": "相关人物",
                    "to": "西湖",
                    "from_original": "苏东坡",
                    "type_match_source": "canonical",
                }
            ],
            "knowledge_path": ["苏轼 -> 西湖"],
        },
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _CaptureOllamaClient)

    answer_question("苏东坡和西湖有什么关系")

    assert "规范化提示" in captured["prompt"]
    assert "苏东坡 → 苏轼" in captured["prompt"]
    assert "苏轼 -[相关人物]-> 西湖" in captured["prompt"]


def test_answer_question_returns_normalization_items(monkeypatch):
    class _PlainOllamaClient:
        def generate(self, prompt: str, *, system: str | None = None) -> str:
            return "结论：苏轼与西湖关系密切。"

    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.91,
                "lexical_score": 0.88,
                "vector_score": 0.95,
                "matched_terms": {"phrases": ["苏东坡", "西湖"]},
                "text": "苏东坡参与西湖治理。",
                "context_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {
            "query_entities": ["苏东坡", "西湖"],
            "resolved_entities": [
                {"query": "苏东坡", "resolved": "苏轼", "match_source": "alias"},
            ],
            "entities": [
                {"name": "苏轼", "type": "人物", "original_name": "苏东坡", "match_source": "alias"},
            ],
            "relations": [
                {
                    "from": "苏轼",
                    "type": "相关人物",
                    "to": "西湖",
                    "original_type": "有关人物",
                    "type_match_source": "alias",
                }
            ],
            "knowledge_path": ["苏轼 -> 西湖"],
        },
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _PlainOllamaClient)

    payload = answer_question("苏东坡和西湖有什么关系")

    assert "用户问题实体：苏东坡 → 苏轼" in payload["normalization"]
    assert "图谱实体：苏东坡 → 苏轼" in payload["normalization"]
    assert "图谱关系：有关人物 → 相关人物" in payload["normalization"]


def test_answer_question_canonicalizes_alias_in_answer(monkeypatch):
    class _AliasOllamaClient:
        def generate(self, prompt: str, *, system: str | None = None) -> str:
            return "苏东坡与西湖关系密切，并主持治理西湖。"

    monkeypatch.setattr("app.rag.orchestrator.load_all_chunks", lambda: [{"chunk_id": "11-1"}])
    monkeypatch.setattr(
        "app.rag.orchestrator.retrieve_top_chunks",
        lambda question, chunks, top_k, **kwargs: [
            {
                "doc_id": 11,
                "chunk_id": "11-1",
                "parent_id": "11-parent-1",
                "section_title": "西湖人物",
                "page": 3,
                "file_path": "data/uploads/demo.pdf",
                "score": 0.91,
                "lexical_score": 0.88,
                "vector_score": 0.95,
                "matched_terms": {"phrases": ["苏东坡", "西湖"]},
                "text": "苏东坡参与西湖治理。",
                "context_text": "苏东坡参与西湖治理，并留下苏堤等重要遗产。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.rag.orchestrator.build_graph_context",
        lambda question: {
            "query_entities": ["苏东坡", "西湖"],
            "resolved_entities": [
                {"query": "苏东坡", "resolved": "苏轼", "match_source": "alias"},
            ],
            "entities": [
                {"name": "苏轼", "type": "人物", "original_name": "苏东坡", "match_source": "alias"},
            ],
            "relations": [{"from": "苏轼", "type": "相关人物", "to": "西湖"}],
            "knowledge_path": ["苏轼 -> 西湖"],
        },
    )
    monkeypatch.setattr("app.rag.orchestrator.OllamaClient", _AliasOllamaClient)

    payload = answer_question("苏东坡和西湖有什么关系")

    assert "苏轼" in payload["answer"]
    assert "苏东坡与西湖关系密切" not in payload["answer"]
