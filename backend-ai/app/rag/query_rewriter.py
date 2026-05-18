"""Query rewriter — resolves pronouns and context references from conversation history.

Extracts the existing _condense_question logic from orchestrator.py into a standalone
module for multi-turn conversational context resolution.
"""

from app.core.config import settings
from app.llm import OllamaClient


def rewrite_query(question: str, history: list[dict]) -> str:
    """Rewrite a follow-up question into a self-contained retrieval query.

    If the question already stands alone (no history or no anaphora), returns it unchanged.
    Otherwise uses an LLM call to resolve pronouns, omissions, and context references
    like 那, 这里, 附近, 它, 这个, 上面说的, 刚才那个 etc.
    """
    if not history:
        return question

    history_text = "\n".join(
        f"{'用户' if item['role'] == 'user' else '助手'}: {item['content']}"
        for item in history[-8:]
    )

    prompt = (
        "你是一个查询改写助手。根据对话历史和用户的当前问题，把当前问题改写为一个"
        "独立、自包含的问题，以便无关上下文的检索系统能正确理解。\n\n"
        "规则：\n"
        "- 如果用户问题中包含指代（如\"第一个\"、\"它\"、\"刚才那个\"），请解析为具体实体名称。\n"
        "- 如果用户问题是独立的、不需要上下文就能理解，请原样返回。\n"
        "- 只输出改写后的问题文本，不要输出其他内容。\n\n"
        f"对话历史：\n{history_text}\n\n"
        f"用户当前问题: {question}\n\n"
        "改写后的问题:"
    )

    try:
        result = OllamaClient(model=settings.qa_model).generate(
            prompt,
            system="你是一个精确的查询改写助手。只输出改写后的问题。",
            think=False,
            timeout_sec=30,
        )
        condensed = str(result or "").strip()
        if condensed and len(condensed) >= 2:
            return condensed
    except Exception:
        pass
    return question


def needs_rewrite(question: str, history: list[dict]) -> bool:
    """Quick check: does this question likely need rewriting?"""
    if not history:
        return False
    q = str(question or "")
    anaphora_markers = {"那", "它", "这个", "那个", "这里", "那里", "上面", "刚才",
                        "第一个", "第二个", "这些", "那些", "他", "她", "附近", "旁边"}
    return any(marker in q for marker in anaphora_markers)
