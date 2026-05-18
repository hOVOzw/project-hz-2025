import math
import re
from dataclasses import dataclass
from typing import Callable


def _normalize_text(text: str) -> str:
    value = str(text or "").replace("\u3000", " ")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _is_heading(block: str) -> bool:
    candidate = block.strip()
    if not candidate or "\n" in candidate:
        return False
    if len(candidate) > 32:
        return False
    return bool(
        re.match(r"^(第[一二三四五六七八九十百0-9]+[章节部分篇]|[0-9一二三四五六七八九十]+[、.．])", candidate)
    )


def _split_blocks(text: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    return [block.strip() for block in re.split(r"\n{2,}", normalized) if block.strip()]


def _split_sentences(text: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []

    parts = re.split(r"(?<=[。！？!?；;])\s*|\n+", normalized)
    sentences = [part.strip() for part in parts if part.strip()]
    if sentences:
        return sentences
    return [normalized]


def _clip_title(text: str) -> str:
    candidate = _normalize_text(text).replace("\n", " ")
    return candidate[:40] if candidate else "未命名章节"


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    numerator = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(value) * float(value) for value in left))
    right_norm = math.sqrt(sum(float(value) * float(value) for value in right))
    if left_norm <= 0 or right_norm <= 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def _average_embedding(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    width = len(vectors[0])
    if width <= 0:
        return []
    totals = [0.0] * width
    count = 0
    for vector in vectors:
        if len(vector) != width:
            continue
        count += 1
        for index, value in enumerate(vector):
            totals[index] += float(value)
    if count <= 0:
        return []
    return [value / count for value in totals]


@dataclass
class _ParentSection:
    page: int
    page_start: int
    page_end: int
    section_title: str
    parent_text: str


def _build_parent_sections(pages: list[dict], parent_target_chars: int) -> list[_ParentSection]:
    sections: list[_ParentSection] = []
    active_title = "文档内容"

    for page in pages:
        page_no = int(page.get("page", 0) or 0)
        blocks = _split_blocks(str(page.get("text") or ""))
        if not blocks:
            continue

        buffer: list[str] = []
        buffer_title = active_title
        for block in blocks:
            if _is_heading(block):
                if buffer:
                    sections.append(
                        _ParentSection(
                            page=page_no,
                            page_start=page_no,
                            page_end=page_no,
                            section_title=_clip_title(buffer_title),
                            parent_text="\n\n".join(buffer).strip(),
                        )
                    )
                    buffer = []
                active_title = block
                buffer_title = block
                continue

            if not buffer:
                buffer_title = active_title

            candidate = ("\n\n".join(buffer + [block])).strip()
            if buffer and len(candidate) > parent_target_chars:
                sections.append(
                    _ParentSection(
                        page=page_no,
                        page_start=page_no,
                        page_end=page_no,
                        section_title=_clip_title(buffer_title),
                        parent_text="\n\n".join(buffer).strip(),
                    )
                )
                buffer = [block]
                buffer_title = active_title
                continue

            buffer.append(block)

        if buffer:
            sections.append(
                _ParentSection(
                    page=page_no,
                    page_start=page_no,
                    page_end=page_no,
                    section_title=_clip_title(buffer_title),
                    parent_text="\n\n".join(buffer).strip(),
                )
            )

    return [section for section in sections if section.parent_text]


def build_semantic_chunks(
    doc_id: int,
    file_path: str,
    pages: list[dict],
    embed_texts: Callable[[list[str]], list[list[float]]],
    *,
    parent_target_chars: int = 1400,
    child_target_chars: int = 320,
    similarity_threshold: float = 0.78,
    max_sentences: int = 6,
) -> list[dict]:
    parent_sections = _build_parent_sections(pages, parent_target_chars=parent_target_chars)
    chunks: list[dict] = []
    chunk_index = 0

    for parent_index, section in enumerate(parent_sections, start=1):
        sentences = _split_sentences(section.parent_text)
        if not sentences:
            continue

        sentence_embeddings = embed_texts(sentences)
        if len(sentence_embeddings) != len(sentences):
            raise ValueError("embedding count does not match sentence count")

        parent_id = f"{doc_id}-parent-{parent_index}"
        current_sentences: list[str] = []
        current_vectors: list[list[float]] = []

        for sentence, vector in zip(sentences, sentence_embeddings):
            candidate_sentences = current_sentences + [sentence]
            candidate_text = "".join(candidate_sentences)
            current_average = _average_embedding(current_vectors)
            similarity = _cosine_similarity(current_average, vector) if current_vectors else 1.0

            should_split = bool(
                current_sentences
                and (
                    len(candidate_text) > child_target_chars
                    or len(candidate_sentences) > max_sentences
                    or similarity < similarity_threshold
                )
            )
            if should_split:
                chunk_index += 1
                chunk_text = "".join(current_sentences).strip()
                chunks.append(
                    {
                        "chunk_id": f"{doc_id}-{chunk_index}",
                        "parent_id": parent_id,
                        "doc_id": doc_id,
                        "file_path": file_path,
                        "page": section.page,
                        "page_start": section.page_start,
                        "page_end": section.page_end,
                        "section_title": section.section_title,
                        "text": chunk_text,
                        "parent_text": section.parent_text,
                        "sentence_count": len(current_sentences),
                        "char_count": len(chunk_text),
                        "embedding": _average_embedding(current_vectors),
                        "semantic_boundary_score": round(similarity, 4),
                    }
                )
                current_sentences = [sentence]
                current_vectors = [vector]
                continue

            current_sentences = candidate_sentences
            current_vectors = current_vectors + [vector]

        if current_sentences:
            chunk_index += 1
            chunk_text = "".join(current_sentences).strip()
            chunks.append(
                {
                    "chunk_id": f"{doc_id}-{chunk_index}",
                    "parent_id": parent_id,
                    "doc_id": doc_id,
                    "file_path": file_path,
                    "page": section.page,
                    "page_start": section.page_start,
                    "page_end": section.page_end,
                    "section_title": section.section_title,
                    "text": chunk_text,
                    "parent_text": section.parent_text,
                    "sentence_count": len(current_sentences),
                    "char_count": len(chunk_text),
                    "embedding": _average_embedding(current_vectors),
                    "semantic_boundary_score": 1.0,
                }
            )

    for index, chunk in enumerate(chunks):
        chunk["prev_chunk_id"] = chunks[index - 1]["chunk_id"] if index > 0 else None
        chunk["next_chunk_id"] = chunks[index + 1]["chunk_id"] if index + 1 < len(chunks) else None

    return chunks
