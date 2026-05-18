from typing import Callable
from pathlib import Path

from app.core.config import settings
from app.ingest.semantic_chunking import build_semantic_chunks

STRUCTURED_DOCUMENT_EXTENSIONS = {".csv", ".tsv", ".json", ".jsonl", ".xlsx"}


def build_chunks(
    doc_id: int,
    file_path: str,
    pages: list[dict],
    embed_texts: Callable[[list[str]], list[list[float]]],
) -> list[dict]:
    if Path(file_path).suffix.lower() in STRUCTURED_DOCUMENT_EXTENSIONS:
        return build_record_chunks(doc_id, file_path, pages, embed_texts)

    return build_semantic_chunks(
        doc_id=doc_id,
        file_path=file_path,
        pages=pages,
        embed_texts=embed_texts,
        parent_target_chars=settings.semantic_chunk_parent_size,
        child_target_chars=settings.semantic_chunk_target_size,
        similarity_threshold=settings.semantic_chunk_similarity_threshold,
        max_sentences=settings.semantic_chunk_max_sentences,
    )


def build_record_chunks(
    doc_id: int,
    file_path: str,
    pages: list[dict],
    embed_texts: Callable[[list[str]], list[list[float]]],
) -> list[dict]:
    records: list[dict] = []
    for page in pages:
        text = str(page.get("text") or "").strip()
        if not text:
            continue
        records.append(
            {
                "text": text,
                "embedding_text": str(page.get("embedding_text") or text).strip(),
                "page": int(page.get("page", 0) or 0),
                "row_index": page.get("row_index"),
                "section_title": page.get("section_title"),
                "metadata": page.get("metadata") or {},
            }
        )

    embeddings = embed_texts([record["embedding_text"] for record in records]) if records else []
    chunks: list[dict] = []
    for index, record in enumerate(records, start=1):
        page_no = record["page"]
        text = record["text"]
        chunks.append(
            {
                "chunk_id": f"{doc_id}-{index}",
                "parent_id": f"{doc_id}-record-{index}",
                "doc_id": doc_id,
                "file_path": file_path,
                "page": page_no,
                "page_start": page_no,
                "page_end": page_no,
                "section_title": str(record.get("section_title") or f"Record {index}"),
                "text": text,
                "parent_text": text,
                "embedding_text": record["embedding_text"],
                "sentence_count": 1,
                "char_count": len(text),
                "embedding": embeddings[index - 1] if index - 1 < len(embeddings) else [],
                "semantic_boundary_score": 1.0,
                "row_index": record.get("row_index"),
                "metadata": record.get("metadata") or {},
            }
        )

    for index, chunk in enumerate(chunks):
        chunk["prev_chunk_id"] = chunks[index - 1]["chunk_id"] if index > 0 else None
        chunk["next_chunk_id"] = chunks[index + 1]["chunk_id"] if index + 1 < len(chunks) else None
    return chunks
