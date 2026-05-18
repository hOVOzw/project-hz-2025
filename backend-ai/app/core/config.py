import os
from pydantic import BaseModel


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return value if value > 0 else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw.strip())
    except ValueError:
        return default
    return value


def _env_str(name: str, default: str) -> str:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip()
    return value if value else default


def _env_csv(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None:
        values = default
    else:
        values = [item.strip() for item in raw.split(",") if item.strip()]
        if not values:
            values = default

    deduped: list[str] = []
    for value in values:
        if value not in deduped:
            deduped.append(value)
    return deduped


class Settings(BaseModel):
    llm_graph_builder_mode: str = _env_str("LLM_GRAPH_BUILDER_MODE", "local")
    llm_graph_builder_model: str = _env_str("LLM_GRAPH_BUILDER_MODEL", "ollama_phi4")
    llm_graph_builder_neo4j_uri: str = _env_str(
        "LLM_GRAPH_BUILDER_NEO4J_URI", "neo4j://127.0.0.1:7687"
    )
    llm_graph_builder_neo4j_username: str = _env_str(
        "LLM_GRAPH_BUILDER_NEO4J_USERNAME", "neo4j"
    )
    llm_graph_builder_neo4j_password: str = _env_str(
        "LLM_GRAPH_BUILDER_NEO4J_PASSWORD", ""
    )
    llm_graph_builder_neo4j_database: str = _env_str("LLM_GRAPH_BUILDER_NEO4J_DATABASE", "neo4j")

    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_api_key: str = _env_str("OLLAMA_API_KEY", "")
    llm_graph_builder_direct: bool = _env_bool("LLM_GRAPH_BUILDER_DIRECT", True)
    qa_model: str = _env_str("QA_MODEL", "qwen3.5:9b")
    query_understanding_enabled: bool = _env_bool("QUERY_UNDERSTANDING_ENABLED", False)
    query_understanding_model: str = _env_str("QUERY_UNDERSTANDING_MODEL", "qwen3:14b")
    query_understanding_think: bool = _env_bool("QUERY_UNDERSTANDING_THINK", False)
    knowledge_path_summary_enabled: bool = _env_bool("KNOWLEDGE_PATH_SUMMARY_ENABLED", False)
    knowledge_path_summary_model: str = _env_str("KNOWLEDGE_PATH_SUMMARY_MODEL", "qwen3.5:0.8b")
    knowledge_path_summary_max_items: int = _env_int("KNOWLEDGE_PATH_SUMMARY_MAX_ITEMS", 1)
    knowledge_path_summary_timeout_sec: int = _env_int("KNOWLEDGE_PATH_SUMMARY_TIMEOUT_SEC", 45)
    qa_think: bool = _env_bool("QA_THINK", False)
    qa_num_predict: int = _env_int("QA_NUM_PREDICT", 512)
    embedding_model: str = _env_str("EMBEDDING_MODEL", "qwen3-embedding:0.6b")
    qa_temperature: float = _env_float("QA_TEMPERATURE", 0.2)
    qa_timeout_sec: int = _env_int("QA_TIMEOUT_SEC", 7200)
    embedding_timeout_sec: int = _env_int("EMBEDDING_TIMEOUT_SEC", 7200)
    embedding_max_chars: int = _env_int("EMBEDDING_MAX_CHARS", 4096)
    embedding_min_chars: int = _env_int("EMBEDDING_MIN_CHARS", 512)
    embedding_batch_size: int = _env_int("EMBEDDING_BATCH_SIZE", 4)
    embedding_batch_max_chars: int = _env_int("EMBEDDING_BATCH_MAX_CHARS", 16384)
    embedding_retry_count: int = _env_int("EMBEDDING_RETRY_COUNT", 3)
    embedding_retry_backoff_sec: int = _env_int("EMBEDDING_RETRY_BACKOFF_SEC", 2)
    embedding_request_interval_ms: int = _env_int("EMBEDDING_REQUEST_INTERVAL_MS", 0)
    structured_embedding_columns: list[str] = _env_csv(
        "STRUCTURED_EMBEDDING_COLUMNS",
        [
            "name",
            "title",
            "category_label",
            "keyword_hits",
            "type",
            "province_name",
            "city_name",
            "district_name",
            "address",
            "longitude",
            "latitude",
            "business_area",
            "alias_name",
            "tag_text",
            "rating",
            "business_hours",
            "tel",
            "website",
        ],
    )
    structured_embedding_max_cell_chars: int = _env_int("STRUCTURED_EMBEDDING_MAX_CELL_CHARS", 120)
    qa_retrieval_top_k: int = _env_int("QA_RETRIEVAL_TOP_K", 5)
    qa_context_max_chars: int = _env_int("QA_CONTEXT_MAX_CHARS", 3000)
    qa_graph_enabled: bool = _env_bool("QA_GRAPH_ENABLED", True)
    qa_vector_min_score: float = _env_float("QA_VECTOR_MIN_SCORE", 0.25)
    rrf_k: int = _env_int("RRF_K", 60)
    qa_lexical_weight: float = _env_float("QA_LEXICAL_WEIGHT", 0.45)
    qa_vector_weight: float = _env_float("QA_VECTOR_WEIGHT", 0.55)
    qa_min_score: float = _env_float("QA_MIN_SCORE", 0.08)
    qa_parent_context_chars: int = _env_int("QA_PARENT_CONTEXT_CHARS", 900)
    semantic_chunk_parent_size: int = _env_int("SEMANTIC_CHUNK_PARENT_SIZE", 900)
    semantic_chunk_target_size: int = _env_int("SEMANTIC_CHUNK_TARGET_SIZE", 500)
    semantic_chunk_similarity_threshold: float = _env_float("SEMANTIC_CHUNK_SIMILARITY_THRESHOLD", 0.82)
    semantic_chunk_max_sentences: int = _env_int("SEMANTIC_CHUNK_MAX_SENTENCES", 4)
    llm_graph_builder_enabled: bool = _env_bool("LLM_GRAPH_BUILDER_ENABLED", True)


settings = Settings()

