from app.rag.index_store import load_doc_index, save_doc_index


def test_index_store_persists_parent_and_embedding(tmp_path, monkeypatch):
    monkeypatch.setattr("app.rag.index_store.index_dir", lambda: tmp_path)
    payload = save_doc_index(
        9,
        "data/uploads/a.pdf",
        [
            {
                "chunk_id": "9-1",
                "parent_id": "9-parent-1",
                "doc_id": 9,
                "page": 1,
                "file_path": "data/uploads/a.pdf",
                "text": "西湖位于杭州",
                "embedding": [0.1, 0.2, 0.3],
            }
        ],
    )
    loaded = load_doc_index(9)
    assert payload["chunk_count"] == 1
    assert payload["index_version"] == 2
    assert loaded["chunks"][0]["parent_id"] == "9-parent-1"
    assert loaded["chunks"][0]["embedding"] == [0.1, 0.2, 0.3]
