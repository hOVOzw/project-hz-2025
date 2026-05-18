from app.ingest.semantic_chunking import build_semantic_chunks


def test_build_semantic_chunks_creates_parent_child_structure():
    pages = [
        {
            "page": 1,
            "text": "第一章 西湖概述\n\n西湖位于杭州，是著名湖泊。\n\n苏东坡与西湖治理关系密切，他组织疏浚并留下苏堤。",
        }
    ]

    chunks = build_semantic_chunks(
        doc_id=11,
        file_path="data/uploads/demo.pdf",
        pages=pages,
        child_target_chars=18,
        embed_texts=lambda texts: [[float(index + 1)] * 4 for index, _ in enumerate(texts)],
    )

    assert len(chunks) >= 2
    assert all(chunk["parent_id"] for chunk in chunks)
    assert all("embedding" in chunk for chunk in chunks)
    assert all("section_title" in chunk for chunk in chunks)
    assert chunks[0]["next_chunk_id"] == chunks[1]["chunk_id"]
