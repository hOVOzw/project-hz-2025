"""将多路检索证据按分区标签格式组装为结构化提示词。"""
  [用户原始问题] / [改写问题] / [知识库证据] / [图谱证据] / [社区证据]
"""

from typing import Any, Dict, List

from app.core.config import settings


def build_context(
    *,
    user_question: str,
    rewritten_query: str = "",
    history_text: str = "",
    kb_evidence: List[Dict[str, Any]] | None = None,
    graph_entity_evidence: List[Dict[str, Any]] | None = None,
    graph_relation_evidence: List[Dict[str, Any]] | None = None,
    graph_community_evidence: List[Dict[str, Any]] | None = None,
) -> str:
    """Assemble structured prompt context from multi-source evidence."""
    kb_evidence = kb_evidence or []
    graph_entity_evidence = graph_entity_evidence or []
    graph_relation_evidence = graph_relation_evidence or []
    graph_community_evidence = graph_community_evidence or []

    parts: list[str] = []

    # History
    if history_text:
        parts.append(f"【最近对话历史】\n{history_text}")

    # KB evidence
    if kb_evidence:
        kb_lines = ["【知识库证据】"]
        for i, ev in enumerate(kb_evidence[:8], start=1):
            title = ev.get("title", "")
            content = ev.get("content", "")
            source = ev.get("source", "")
            kb_lines.append(
                f"[KB-{i}]\n"
                f"标题: {title}\n"
                f"来源: {source}\n"
                f"内容: {content[:settings.qa_parent_context_chars]}"
            )
        parts.append("\n\n".join(kb_lines))

    # Graph entity evidence
    if graph_entity_evidence:
        ent_lines = ["【图谱实体证据】"]
        for i, ev in enumerate(graph_entity_evidence[:5], start=1):
            name = ev.get("name", ev.get("entity_name", ""))
            etype = ev.get("type", "")
            desc = ev.get("description", "")
            ent_lines.append(f"[Entity-{i}] 实体: {name}  类型: {etype}\n描述: {desc}")
        parts.append("\n\n".join(ent_lines))

    # Graph relation evidence
    if graph_relation_evidence:
        rel_lines = ["【图谱关系证据】"]
        for i, ev in enumerate(graph_relation_evidence[:5], start=1):
            src = ev.get("from", ev.get("source_entity", ""))
            rtype = ev.get("type", ev.get("relation", ""))
            dst = ev.get("to", ev.get("target_entity", ""))
            rel_lines.append(f"[Relation-{i}] {src} --{rtype}--> {dst}")
        parts.append("\n\n".join(rel_lines))

    # Graph community evidence
    if graph_community_evidence:
        comm_lines = ["【图谱社区证据】"]
        for i, ev in enumerate(graph_community_evidence[:5], start=1):
            title = ev.get("community_title", "")
            summary = ev.get("summary", "")
            ents = ev.get("key_entities", [])
            comm_lines.append(
                f"[Community-{i}] {title}\n"
                f"核心实体: {'、'.join(ents[:10]) if ents else '-'}\n"
                f"摘要: {summary}"
            )
        parts.append("\n\n".join(comm_lines))

    # Final
    parts.insert(0, f"【用户问题】\n{user_question}")
    if rewritten_query and rewritten_query != user_question:
        parts.insert(1, f"【改写后的问题】\n{rewritten_query}")

    return "\n\n".join(parts)
