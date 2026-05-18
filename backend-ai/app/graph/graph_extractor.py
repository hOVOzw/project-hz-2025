"""中文提示词驱动的实体关系提取，每批chunk送LLM提取JSON后容错解析，直接写入Neo4j。"""
No LangChain dependency.
"""

import json
import logging
import re
import time
from typing import Any, Dict, List, Tuple

from app.core.config import settings  # noqa: E402

logger = logging.getLogger("backend-ai.graph.extractor")

_NEO4J_DRIVER = None

_EXTRACTION_PROMPT = """从以下文本中提取实体和关系，输出严格的JSON格式。

规则：
1. 实体只提取有具体名称的，不要提取"佛"、"铜雕"等泛称或修饰词
2. 同一事物的多个名称不要拆成多个实体（如皇妃塔=雷峰塔，只保留一个主名）
3. 年份日期（如1924年、太平兴国二年）不提取为实体
4. 必提取关系：谁建造了什么（建造）、位于哪里（位于）、属于哪个更大的景区/分类（属于）
5. 关系必须连接两个已提取的实体

输出格式示例（只输出JSON，实体类型和关系类型根据内容自行判断）：
{"entities":[{"name":"雷峰塔","type":"建筑"},{"name":"钱俶","type":"人物"}],"relations":[{"from":"钱俶","type":"建造","to":"雷峰塔"},{"from":"雷峰塔","type":"位于","to":"杭州"}]}

文本：
"""


def _get_neo4j_driver():
    global _NEO4J_DRIVER
    if _NEO4J_DRIVER is None:
        from neo4j import GraphDatabase
        _NEO4J_DRIVER = GraphDatabase.driver(
            settings.llm_graph_builder_neo4j_uri,
            auth=(
                settings.llm_graph_builder_neo4j_username,
                settings.llm_graph_builder_neo4j_password,
            ),
        )
    return _NEO4J_DRIVER


def extract_graph_from_chunks(
    chunks: List[Dict[str, Any]],
    *,
    doc_id: int = 0,
    allowed_nodes: List[str] | None = None,
    allowed_relationships: List[str] | None = None,
) -> Tuple[int, int]:
    if not chunks:
        return 0, 0

    # Fast path: structured CSV/TSV records — parse columns directly, no LLM needed
    if _is_structured_csv(chunks):
        _set_graph_status(doc_id, "processing")
        t0 = time.time()
        ec, rc = _extract_csv_graph(chunks, doc_id)
        logger.info("CSV graph: %d entities, %d relations in %.1fs (no LLM)", ec, rc, time.time() - t0)
        _set_graph_status(doc_id, "completed")
        return ec, rc

    from app.llm.ollama_client import OllamaClient

    _set_graph_status(doc_id, "processing")
    t0 = time.time()
    client = OllamaClient(model=settings.qa_model)

    # Batch chunks (5 per batch)
    batch_size = 5
    batches: list[str] = []
    texts = [c.get("text", "").strip() for c in chunks if c.get("text", "").strip()]
    for i in range(0, len(texts), batch_size):
        batch_text = "\n\n---\n\n".join(texts[i : i + batch_size])
        if batch_text.strip():
            batches.append(batch_text)

    logger.info("extracting graph from %d chunks → %d batches", len(texts), len(batches))

    all_entities: List[Dict] = []
    all_relations: List[Dict] = []

    for i, batch_text in enumerate(batches, start=1):
        prompt = _EXTRACTION_PROMPT + batch_text[:3000]  # cap per batch
        last_err = None
        for attempt in range(1, 4):
            try:
                result = client.generate(
                    prompt, system="你是一个精确的实体关系提取器。只输出JSON。",
                    think=False, timeout_sec=60, num_predict=512, temperature=0,
                )
                parsed = _parse_extraction_json(result)
                all_entities.extend(parsed.get("entities", []))
                all_relations.extend(parsed.get("relations", []))
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                if attempt < 3:
                    backoff = 5 * attempt  # exponential: 5s, 10s, 15s
                    logger.debug("batch %d/%d attempt %d failed, retry in %ds", i, len(batches), attempt, backoff)
                    time.sleep(backoff)
        if last_err is not None:
            logger.warning("batch %d/%d failed after 3 retries: %s", i, len(batches), last_err)

    # Filter by allowed nodes/relationships if specified
    if allowed_nodes:
        allowed_set = {n.strip().lower() for n in allowed_nodes}
        all_entities = [e for e in all_entities if str(e.get("type", "")).strip().lower() in allowed_set]
    if allowed_relationships:
        allowed_rel_set = {r.strip().lower() for r in allowed_relationships}
        all_relations = [r for r in all_relations if str(r.get("type", "")).strip().lower() in allowed_rel_set]

    # Deduplicate entities by name
    seen_names: set[str] = set()
    unique_entities: List[Dict] = []
    for e in all_entities:
        name = str(e.get("name", "")).strip()
        if name and name not in seen_names:
            seen_names.add(name)
            unique_entities.append(e)

    entity_count = len(unique_entities)
    relation_count = len(all_relations)
    elapsed = time.time() - t0
    logger.info("extracted %d entities, %d relations in %.1fs", entity_count, relation_count, elapsed)

    if entity_count == 0:
        return 0, 0

    # Write to Neo4j
    _set_graph_status(doc_id, "writing")
    try:
        driver = _get_neo4j_driver()
        _write_to_neo4j(driver, unique_entities, all_relations, doc_id)
        _set_graph_status(doc_id, "completed")
    except Exception as exc:
        _set_graph_status(doc_id, "failed")
        logger.error("graph write failed for doc %d: %s", doc_id, exc)
        raise
    return entity_count, relation_count


# ── Status tracking (file-based, lightweight) ──

import os as _os

def _status_path(doc_id: int) -> str:
    from app.rag.index_store import project_root
    d = project_root() / "data" / "graph_status"
    d.mkdir(parents=True, exist_ok=True)
    return str(d / f"doc_{doc_id}.json")


def _set_graph_status(doc_id: int, status: str):
    try:
        with open(_status_path(doc_id), "w", encoding="utf-8") as f:
            json.dump({"doc_id": doc_id, "status": status, "timestamp": time.time()}, f)
    except Exception:
        pass


def get_graph_status(doc_id: int) -> str:
    try:
        with open(_status_path(doc_id), "r", encoding="utf-8") as f:
            return json.load(f).get("status", "unknown")
    except Exception:
        return "unknown"


def _parse_extraction_json(text: str) -> Dict[str, Any]:
    """Parse LLM JSON output with fault tolerance for handling common LLM JSON errors."""
    text = text.strip()
    # Remove markdown code fences
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE | re.DOTALL)
    # Find JSON object boundaries
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    # Remove trailing commas
    text = re.sub(r",\s*([}\]])", r"\1", text)
    # Fix single quotes
    text = re.sub(r"'([^']*)':", r'"\1":', text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        entities = _extract_json_array(text, "entities")
        relations = _extract_json_array(text, "relations")
        return {"entities": entities, "relations": relations}
    # Normalize: flatten scalar values (LLM sometimes puts objects/arrays as strings)
    return _normalize_graph_json(data)


def _normalize_graph_json(data: dict) -> dict:
    """Normalize entity/relation fields — flatten lists/objects that LLM
    incorrectly stringified."""
    for e in data.get("entities", []):
        if isinstance(e, dict):
            for key in ("name", "type"):
                val = e.get(key)
                if isinstance(val, (list, dict)):
                    e[key] = str(val)
                elif isinstance(val, str):
                    e[key] = val.strip()
    for r in data.get("relations", []):
        if isinstance(r, dict):
            for key in ("from", "to", "type"):
                val = r.get(key)
                if isinstance(val, (list, dict)):
                    r[key] = str(val)
                elif isinstance(val, str):
                    r[key] = val.strip()
    return data


def _extract_json_array(text: str, key: str) -> List[Dict]:
    """Extract a JSON array by key name, with per-object fault tolerance."""
    pattern = rf'"{key}"\s*:\s*\[(.*?)\]'
    match = re.search(pattern, text, re.DOTALL)
    if not match:
        return []
    inner = match.group(1)
    result = []
    depth = 0
    start = -1
    for i, ch in enumerate(inner):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                obj_str = inner[start : i + 1]
                obj_str = re.sub(r",\s*}", "}", obj_str)
                obj_str = re.sub(r"'([^']*)':", r'"\1":', obj_str)
                try:
                    result.append(json.loads(obj_str))
                except json.JSONDecodeError:
                    pass
    return result


# ── CSV fast path (no LLM) ──

def _is_structured_csv(chunks: List[Dict]) -> bool:
    """Detect if chunks are structured CSV records (key: value format)."""
    if len(chunks) < 1:
        return False
    sample = str(chunks[0].get("text", ""))
    # CSV records start with "Record N" and contain "name:" lines
    return sample.startswith("Record ") and "name:" in sample


def _parse_csv_fields(chunk_text: str) -> dict:
    """Parse a CSV Record chunk back into a field dict."""
    fields = {}
    for line in chunk_text.split("\n"):
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip().lower()] = value.strip()
    return fields


def _extract_csv_graph(chunks: List[Dict], doc_id: int) -> Tuple[int, int]:
    """Build graph from CSV — LLM-designed schema + fast column mapping."""
    # Phase 1: sample 10 rows, ask LLM to design relationship schema
    sample = "\n\n".join(str(c.get("text", "")) for c in chunks[:10])
    # Collect all field names from sample chunks (first row may have empty fields)
    cols_set: set = set()
    for c in chunks[:10]:
        cols_set.update(_parse_csv_fields(str(c.get("text", ""))).keys())
    cols = sorted(cols_set)
    schema = _llm_csv_schema(sample, cols)
    logger.info("CSV schema (%d rules): %s", len(schema),
                 " ".join(f"{c}->{r}" for c, r in schema[:12]))

    # Phase 2: extract using schema (fast, no LLM per row)
    entities: List[Dict] = []
    relations: List[Dict] = []
    seen_names: set = set()

    for chunk in chunks:
        f = _parse_csv_fields(str(chunk.get("text", "")))
        name = f.get("name", "")
        if not name or name in seen_names:
            continue
        seen_names.add(name)
        etype = f.get("category_label", "其他") or "其他"
        entities.append({"name": name, "type": etype})

        for col, rel_type in schema:
            value = f.get(col, "")
            if not value or rel_type == "属性":
                continue
            for part in value.replace("；", ";").split(";"):
                part = part.strip()
                if part and part != name:
                    relations.append({"from": name, "type": rel_type, "to": part})
                    tmap = {"city_name": "城市", "district_name": "区县",
                            "business_area": "商圈", "category_label": "分类",
                            "tag_text": "标签", "alias_name": "别名"}
                    entities.append({"name": part, "type": tmap.get(col, "实体")})

    seen = set()
    unique = [e for e in entities if not (e.get("name") in seen or seen.add(e.get("name")))]
    driver = _get_neo4j_driver()
    _write_to_neo4j(driver, unique, relations, doc_id)
    return len(unique), len(relations)


def _llm_csv_schema(sample: str, columns: list[str]) -> list:
    """Ask LLM to design CSV column → relationship mapping."""
    from app.llm.ollama_client import OllamaClient
    lines = [
        "CSV columns: " + ", ".join(sorted(columns)),
        "",
        "Sample data:",
        sample[:2000],
        "",
        "Design relationship types for each column. Format: column_name→relation_type",
        "Use 属性 for fields that should be entity properties (ratings, phone, coords).",
        "Use concise Chinese relation names (位于城市, 有标签, 又名, 属于分类).",
        "Output one mapping per line, nothing else:",
    ]
    prompt = "\n".join(lines)
    try:
        client = OllamaClient(model=settings.qa_model)
        raw = client.generate(
            prompt, system="Output column→relation mappings, one per line. No extra text.",
            think=False, timeout_sec=30, num_predict=200, temperature=0,
        )
        schema = []
        for line in raw.strip().split("\n"):
            line = line.strip()
            if "→" in line:
                col, _, rel = line.partition("→")
                schema.append((col.strip().lower(), rel.strip()))
        return schema or _fallback_csv_schema(columns)
    except Exception:
        return _fallback_csv_schema(columns)


def _fallback_csv_schema(columns: list[str]) -> list:
    """Default mapping when LLM fails."""
    rules = {
        "city_name": "位于城市", "district_name": "位于区县",
        "category_label": "属于分类", "business_area": "位于商圈",
        "alias_name": "又名", "tag_text": "有标签",
    }
    return [(c, rules.get(c, "属性")) for c in columns]


def _write_to_neo4j(driver, entities: List[Dict], relations: List[Dict], doc_id: int = 0):
    db = settings.llm_graph_builder_neo4j_database
    with driver.session(database=db) as session:
        for e in entities:
            name = str(e.get("name", "")).strip()
            etype = str(e.get("type", "实体")).strip()
            if not name:
                continue
            label = etype.replace(" ", "_")
            # Merge entity, append source_doc_id to track which doc produced it
            session.run(
                f"MERGE (n:`{label}` {{name: $name}}) "
                "SET n.id = $name, n.type = $type, "
                "n.source_doc_ids = apoc.coll.toSet("
                "  coalesce(n.source_doc_ids, []) + [$doc_id])",
                name=name, type=etype, doc_id=str(doc_id),
            )

        for r in relations:
            src = str(r.get("from", "")).strip()
            dst = str(r.get("to", "")).strip()
            rtype = str(r.get("type", "相关")).strip().replace(" ", "_")
            if not src or not dst:
                continue
            session.run(
                "MATCH (a {name: $src}) MATCH (b {name: $dst}) "
                f"MERGE (a)-[r:`{rtype}`]->(b)",
                src=src, dst=dst,
            )

    logger.info("wrote %d entities, %d relations to Neo4j", len(entities), len(relations))


def delete_graph_for_doc(doc_id: int) -> int:
    """Remove all entities and relationships created by a specific document."""
    driver = _get_neo4j_driver()
    db = settings.llm_graph_builder_neo4j_database
    removed = 0
    with driver.session(database=db) as session:
        # Remove doc_id from source_doc_ids, delete nodes with no remaining sources
        result = session.run(
            "MATCH (n) WHERE $doc_id IN coalesce(n.source_doc_ids, []) "
            "SET n.source_doc_ids = [x IN n.source_doc_ids WHERE x <> $doc_id] "
            "WITH n WHERE size(coalesce(n.source_doc_ids, [])) = 0 "
            "DETACH DELETE n "
            "RETURN count(n) as cnt",
            doc_id=str(doc_id),
        )
        record = result.single()
        if record:
            removed = record["cnt"]
    logger.info("deleted %d orphaned entities for doc_id=%s", removed, doc_id)
    return removed
