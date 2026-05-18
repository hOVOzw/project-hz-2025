"""基于结构化上下文和系统提示词调用LLM生成最终回答。"""

from typing import Generator

from app.core.config import settings
from app.llm import OllamaClient, OllamaClientError

_SYSTEM_PROMPT = (
    "你是杭州文旅智能问答助手。请根据提供的知识库证据和知识图谱证据回答用户问题。"
    "知识库证据提供原文内容，图谱实体证据提供核心对象，图谱关系证据提供实体之间的关联，"
    "图谱社区证据提供主题级总结。请优先基于证据回答，不要编造不存在的景点、价格、"
    "开放时间、交通信息或关系。如果证据不足，请明确说明资料不足。回答要自然、实用，"
    "适合游客阅读。如果用户的问题是追问，请结合对话历史理解上下文。"
)


def generate_answer(
    context: str,
    *,
    system_prompt: str | None = None,
) -> str:
    """Generate a non-streaming answer from the structured context."""
    system = system_prompt or _SYSTEM_PROMPT
    try:
        answer = OllamaClient(model=settings.qa_model).generate(
            context, system=system, think=settings.qa_think,
        )
        return str(answer or "").strip()
    except OllamaClientError as exc:
        return f"抱歉，生成回答时出现错误：{exc}"


def generate_answer_stream(
    context: str,
    *,
    system_prompt: str | None = None,
) -> Generator[str, None, str]:
    """Generate a streaming answer, yielding tokens."""
    system = system_prompt or _SYSTEM_PROMPT
    full = ""
    for token in OllamaClient(model=settings.qa_model).generate_stream(
        context, system=system, think=settings.qa_think,
    ):
        full += token
        yield token
    return full.strip()
