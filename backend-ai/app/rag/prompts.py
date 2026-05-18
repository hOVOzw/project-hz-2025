from dataclasses import dataclass


@dataclass(frozen=True)
class QaPromptProfile:
    mode: str
    name: str
    answer_goal: str
    answer_shape: str
    cautions: str


PROMPT_PROFILES: dict[str, QaPromptProfile] = {
    "direct": QaPromptProfile(
        mode="direct",
        name="直接问答",
        answer_goal="基于知识库和知识图谱直接回答用户问题，优先给出清楚、准确的结论。",
        answer_shape="用 1 到 3 段自然中文回答，必要时可以列出简短要点。",
        cautions="不要输出 doc_id、chunk_id、page 等内部字段；证据不足时明确说明无法确定。",
    ),
    "guide": QaPromptProfile(
        mode="guide",
        name="导览讲解",
        answer_goal="像文旅导览员一样解释景点、历史、人物和文化背景。",
        answer_shape="用 2 到 4 段有层次的中文讲解，语气亲切但不过度文学化。",
        cautions="不要编造故事；只使用提供的知识库、图谱和常识范围内可验证的信息。",
    ),
    "plan": QaPromptProfile(
        mode="plan",
        name="路线规划",
        answer_goal="根据已有资料给出可执行的游览顺序、重点和注意事项。",
        answer_shape="按路线顺序组织回答，说明每一步的游览理由。",
        cautions="如果资料不足以规划路线，要说明还缺少哪些信息。",
    ),
}

MODE_ALIASES = {
    "general": "direct",
    "compare": "direct",
    "story": "guide",
    "route": "plan",
}


def resolve_prompt_profile(question: str, mode: str | None = None) -> QaPromptProfile:
    requested = str(mode or "").strip().lower()
    requested = MODE_ALIASES.get(requested, requested)
    if requested in PROMPT_PROFILES:
        return PROMPT_PROFILES[requested]

    text = str(question or "")
    if any(term in text for term in ("路线", "规划", "怎么走", "半日游", "一日游", "行程")):
        return PROMPT_PROFILES["plan"]
    if any(term in text for term in ("介绍", "讲解", "故事", "历史", "文化", "导览")):
        return PROMPT_PROFILES["guide"]
    return PROMPT_PROFILES["direct"]


def build_system_prompt(profile: QaPromptProfile) -> str:
    return (
        "你是杭州文旅智能问答助手。请基于下方知识库内容回答用户问题。"
        "回答要简洁准确，使用自然中文。"
        "如果提供的资料确实完全不包含相关信息，回复「抱歉，当前知识库中没有相关信息」。"
    )
