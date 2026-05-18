from app.core.config import settings
from app.llm.ollama_client import OllamaClient, OllamaClientError


def embed_texts(texts: list[str]) -> list[list[float]]:
    max_chars = max(64, int(settings.embedding_max_chars))
    min_chars = max(64, min(max_chars, int(settings.embedding_min_chars)))
    batch_size = max(1, int(settings.embedding_batch_size))
    batch_max_chars = max(max_chars, int(settings.embedding_batch_max_chars))
    grouped_windows = [
        _split_embedding_windows(_normalize_for_embedding(text), max_chars) for text in texts
    ]
    flat_windows = [window for windows in grouped_windows for window in windows]
    if not flat_windows:
        return []

    client = OllamaClient(
        base_url=settings.ollama_base_url,
        model=settings.embedding_model,
        api_key=settings.ollama_api_key,
    )
    flat_embeddings: list[list[float]] = []
    batches = _batch_embedding_windows(flat_windows, batch_size, batch_max_chars)
    for index, batch in enumerate(batches):
        if index > 0 and settings.embedding_request_interval_ms > 0:
            import time

            time.sleep(settings.embedding_request_interval_ms / 1000)
        flat_embeddings.extend(_embed_batch_adaptively(client, batch, min_chars))

    embeddings: list[list[float]] = []
    cursor = 0
    for windows in grouped_windows:
        count = len(windows)
        vectors = flat_embeddings[cursor : cursor + count]
        cursor += count
        embeddings.append(_average_vectors(vectors))
    return embeddings


def _embed_batch_adaptively(
    client: OllamaClient,
    texts: list[str],
    min_chars: int,
) -> list[list[float]]:
    try:
        return client.embed_many(texts)
    except OllamaClientError as exc:
        if not _is_context_length_error(str(exc)):
            raise

        if len(texts) > 1:
            midpoint = max(1, len(texts) // 2)
            return _embed_batch_adaptively(client, texts[:midpoint], min_chars) + _embed_batch_adaptively(
                client, texts[midpoint:], min_chars
            )

        text = texts[0] if texts else ""
        if len(text) <= min_chars:
            raise

        smaller_windows = _split_embedding_windows(text, max(min_chars, len(text) // 2))
        vectors: list[list[float]] = []
        for window in smaller_windows:
            vectors.extend(_embed_batch_adaptively(client, [window], min_chars))
        return [_average_vectors(vectors)]


def _is_context_length_error(message: str) -> bool:
    lowered = message.lower()
    return "context length" in lowered or "input length exceeds" in lowered


def _normalize_for_embedding(text: object) -> str:
    return " ".join(str(text or "").replace("\u3000", " ").split())


def _split_embedding_windows(text: str, max_chars: int) -> list[str]:
    if not text:
        return [""]
    if len(text) <= max_chars:
        return [text]

    windows: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            end = _find_split_boundary(text, start, end, max_chars)
        piece = text[start:end].strip()
        if piece:
            windows.append(piece)
        start = max(end, start + 1)
    return windows or [""]


def _find_split_boundary(text: str, start: int, end: int, max_chars: int) -> int:
    lower_bound = start + max(64, max_chars // 2)
    split_marks = ("\n", "\u3002", "\uff01", "\uff1f", "\uff1b", ";", ".", "!", "?", "\uff0c", ",", " ")
    candidates = [text.rfind(mark, lower_bound, end) for mark in split_marks]
    boundary = max(candidates)
    return boundary + 1 if boundary >= lower_bound else end


def _batch_embedding_windows(texts: list[str], batch_size: int, batch_max_chars: int) -> list[list[str]]:
    batches: list[list[str]] = []
    current: list[str] = []
    current_chars = 0

    for text in texts:
        text_chars = len(text)
        would_exceed_count = len(current) >= batch_size
        would_exceed_chars = bool(current and current_chars + text_chars > batch_max_chars)
        if would_exceed_count or would_exceed_chars:
            batches.append(current)
            current = []
            current_chars = 0

        current.append(text)
        current_chars += text_chars

    if current:
        batches.append(current)
    return batches


def _average_vectors(vectors: list[list[float]]) -> list[float]:
    valid_vectors = [vector for vector in vectors if vector]
    if not valid_vectors:
        return []

    width = len(valid_vectors[0])
    if width <= 0:
        return []

    totals = [0.0] * width
    count = 0
    for vector in valid_vectors:
        if len(vector) != width:
            continue
        count += 1
        for index, value in enumerate(vector):
            totals[index] += float(value)

    if count <= 0:
        return []
    return [value / count for value in totals]
