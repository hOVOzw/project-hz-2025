from pathlib import Path
from typing import Any

from app.core.config import settings


class GraphAdapterError(Exception):
    def __init__(self, message: str, status_code: int | None = None, url: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.url = url


def _to_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _list_graph_sources_local() -> dict[str, Any]:
    """Query Neo4j for graph statistics in local mode."""
    from neo4j import GraphDatabase

    uri = settings.llm_graph_builder_neo4j_uri.strip()
    username = settings.llm_graph_builder_neo4j_username.strip()
    password = settings.llm_graph_builder_neo4j_password.strip()
    db = settings.llm_graph_builder_neo4j_database

    sources: list[dict] = []
    try:
        driver = GraphDatabase.driver(uri, auth=(username, password))
        with driver.session(database=db) as session:
            # Count nodes by label
            node_counts = {}
            r = session.run("MATCH (n) UNWIND labels(n) AS lbl RETURN lbl, count(*) AS cnt")
            for rec in r:
                node_counts[rec["lbl"]] = rec["cnt"]
            total_nodes = sum(node_counts.values())

            # Count relationships by type
            rel_counts = {}
            r = session.run("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS cnt")
            for rec in r:
                rel_counts[rec["t"]] = rec["cnt"]
            total_rels = sum(rel_counts.values())

            # Get source doc_ids
            r = session.run("MATCH (n) WHERE n.source_doc_ids IS NOT NULL "
                            "UNWIND n.source_doc_ids AS sid RETURN DISTINCT sid")
            doc_ids = [rec["sid"] for rec in r]

        driver.close()

        # Build summary
        sources.append({
            "fileName": f"本地图谱 ({len(doc_ids)} 个文档)",
            "status": "Completed",
            "entityCount": total_nodes,
            "relationCount": total_rels,
            "nodeCount": total_nodes,
            "entityNodeCount": total_nodes,
            "relationshipCount": total_rels,
            "entityEntityRelCount": total_rels,
        })
    except Exception as exc:
        return {"status": "error", "sources": [], "message": str(exc)}

    return {"status": "ok", "sources": sources}


def _resolve_doc_file_path(file_path: str) -> Path:
    path = Path(file_path)
    if path.is_absolute():
        return path
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "data").exists() or (parent / "AGENTS.md").exists():
            return (parent / file_path).resolve()
    return path.resolve()


def _get_existing_graph_source(credentials: dict[str, str], file_name: str) -> dict[str, Any] | None:
    source_payload, _ = _request_with_fallback(
        method="POST",
        base_url=settings.llm_graph_builder_base_url,
        primary_path="/sources_list",
        fallback_paths=["/api/sources_list"],
        timeout_sec=settings.llm_graph_builder_timeout_sec,
        form_payload=credentials,
    )
    return _find_source_by_file_name(source_payload, file_name)


def build_graph(doc_id: int, doc_index: dict[str, Any], *, force_rebuild: bool = False) -> dict[str, Any]:
    if not settings.llm_graph_builder_enabled:
        return {
            "status": "ok",
            "doc_id": doc_id,
            "entities": 0,
            "relations": 0,
            "message": "accepted: llm-graph-builder disabled by config",
        }
    mode = settings.llm_graph_builder_mode.lower()
    if mode == "local":
        return _build_graph_local(doc_id, doc_index)
    if mode == "native":
        return _build_graph_native(doc_id, doc_index, force_rebuild=force_rebuild)
    return _build_graph_json(doc_id, doc_index)


def _build_graph_local(doc_id: int, doc_index: dict[str, Any]) -> dict[str, Any]:
    """Build graph locally — LLMGraphTransformer + Ollama, direct Neo4j write."""
    # Lazy imports to avoid circular dependency (adapter ↔ rag.index_store)
    from app.rag.index_store import load_doc_index  # noqa: E402

    doc_data = load_doc_index(doc_id) if doc_id > 0 else doc_index
    if not doc_data:
        return {"status": "error", "doc_id": doc_id, "message": "document index not found"}

    chunks = doc_data.get("chunks") or []
    if not chunks:
        return {"status": "error", "doc_id": doc_id, "message": "document has no chunks"}

    try:
        from app.graph.graph_extractor import extract_graph_from_chunks
        entity_count, relation_count = extract_graph_from_chunks(chunks, doc_id=doc_id)
    except Exception as exc:
        return {"status": "error", "doc_id": doc_id, "message": str(exc)}

    return {
        "status": "ok",
        "doc_id": doc_id,
        "entities": entity_count,
        "relations": relation_count,
        "message": f"extracted {entity_count} entities, {relation_count} relations via local LLM",
    }


def build_graph_from_file(file_path: str, *, force_rebuild: bool = False) -> dict[str, Any]:
    if not settings.llm_graph_builder_enabled:
        return {
            "status": "ok",
            "doc_id": 0,
            "source_name": Path(file_path).name,
            "entities": 0,
            "relations": 0,
            "message": "accepted: llm-graph-builder disabled by config",
        }
    mode = settings.llm_graph_builder_mode.lower()
    if mode == "local":
        # Parse file → chunks → graph extraction
        from app.ingest.document_parser import extract_document_pages  # noqa: E402
        from app.graph.graph_extractor import extract_graph_from_chunks  # noqa: E402

        resolved = _resolve_doc_file_path(file_path)
        if not resolved.exists():
            raise GraphAdapterError(f"file not found: {file_path}")
        pages = extract_document_pages(resolved)
        # Build simple chunks from pages (no embedding needed for graph extraction)
        chunks = []
        for idx, page in enumerate(pages, start=1):
            text = page.get("text", "")
            if text.strip():
                chunks.append({
                    "chunk_id": f"file-{idx}", "doc_id": 0,
                    "text": text, "file_path": file_path,
                })
        entity_count, relation_count = extract_graph_from_chunks(chunks, doc_id=0)
        return {
            "status": "ok", "doc_id": 0,
            "source_name": Path(file_path).name,
            "entities": entity_count, "relations": relation_count,
            "message": f"extracted {entity_count} entities, {relation_count} relations via local LLM",
        }
    if mode != "native":
        raise GraphAdapterError("independent graph file build requires native or local llm-graph-builder mode")

    payload = _build_graph_native(0, {"file_path": file_path}, force_rebuild=force_rebuild)
    payload["source_name"] = Path(file_path).name
    return payload


def query_neighbours(entity_id: str, entity_type: str = "") -> dict[str, Any]:
    """Query direct 1-hop neighbours of an entity from Neo4j."""
    if not settings.llm_graph_builder_enabled:
        return {"status": "ok", "entities": [], "relations": []}

    uri = settings.llm_graph_builder_neo4j_uri.strip()
    username = settings.llm_graph_builder_neo4j_username.strip()
    password = settings.llm_graph_builder_neo4j_password.strip()

    if not (uri and username and password):
        return {"status": "error", "message": "Neo4j credentials not configured"}

    try:
        from neo4j import GraphDatabase

        driver = GraphDatabase.driver(uri, auth=(username, password))
        with driver.session(database=settings.llm_graph_builder_neo4j_database) as session:
            result = session.run(
                "MATCH (n)-[r]-(m) WHERE n.id = $id OR n.name = $id "
                "RETURN n, r, m LIMIT 20",
                id=entity_id,
            )
            records = list(result)

        nodes = []
        edges = []
        seen_nodes = set()
        for record in records:
            n_node = record["n"]
            m_node = record["m"]
            rel = record["r"]

            for node_data in [n_node, m_node]:
                node_id = str(node_data.get("id") or node_data.element_id)
                if node_id not in seen_nodes:
                    seen_nodes.add(node_id)
                    label = str(node_data.get("name") or node_data.get("id") or node_id)
                    node_type = ""
                    if node_data.labels:
                        node_type = str(next(iter(node_data.labels))).replace("__Entity__", "")
                    nodes.append({
                        "id": node_id, "name": label, "type": node_type or entity_type,
                        "source_doc_ids": list(node_data.get("source_doc_ids") or []),
                    })

            from_id = str(n_node.get("id") or n_node.element_id)
            to_id = str(m_node.get("id") or m_node.element_id)
            rel_type = str(rel.type) if hasattr(rel, "type") else ""
            edges.append({"from": from_id, "type": rel_type, "to": to_id})

        driver.close()
        return {"status": "ok", "entities": nodes, "relations": edges}

    except Exception as e:
        return {"status": "error", "message": str(e)}


def _query_graph_direct_multi(queries: list[str]) -> dict[str, Any]:
    """Query Neo4j directly for multiple seed terms in ONE Cypher call."""
    uri = settings.llm_graph_builder_neo4j_uri.strip()
    username = settings.llm_graph_builder_neo4j_username.strip()
    password = settings.llm_graph_builder_neo4j_password.strip()
    if not (uri and username and password) or not queries:
        return {"status": "ok", "entities": [], "relations": []}

    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(uri, auth=(username, password))
        with driver.session(database=settings.llm_graph_builder_neo4j_database) as session:
            seed_result = session.run(
                "UNWIND $queries AS q MATCH (n) WHERE n.name CONTAINS q OR n.id = q RETURN DISTINCT n LIMIT 10",
                queries=queries,
            )
            seed_ids = [str(r["n"].get("id") or r["n"].element_id) for r in seed_result]
            if not seed_ids:
                driver.close()
                return {"status": "ok", "query": queries[0], "entities": [], "relations": [], "knowledge_path": []}

            result = session.run(
                "UNWIND $seeds AS sid MATCH (n)-[r]-(m) WHERE n.id = sid OR n.name = sid RETURN n, r, m LIMIT 50",
                seeds=seed_ids,
            )
            records = list(result)

        nodes, edges, seen = [], [], set()
        for rec in records:
            for nd in [rec["n"], rec["m"]]:
                nid = str(nd.get("id") or nd.element_id)
                if nid not in seen:
                    seen.add(nid)
                    ntype = str(next(iter(nd.labels))).replace("__Entity__", "").replace("_", "") if nd.labels else ""
                    nodes.append({
                        "id": nid, "name": str(nd.get("name") or nd.get("id") or nid),
                        "type": ntype or "Entity",
                        "source_doc_ids": list(nd.get("source_doc_ids") or []),
                    })
            fid = str(rec["n"].get("id") or rec["n"].element_id)
            tid = str(rec["m"].get("id") or rec["m"].element_id)
            rtype = str(rec["r"].type) if hasattr(rec["r"], "type") else ""
            edges.append({"from": fid, "type": rtype, "to": tid})

        driver.close()
        return {"status": "ok", "query": queries[0], "entities": nodes, "relations": edges, "knowledge_path": []}
    except Exception as e:
        return {"status": "error", "message": str(e), "entities": [], "relations": []}


def query_graph(query: str) -> dict[str, Any]:
    if not settings.llm_graph_builder_enabled:
        return {
            "status": "ok",
            "query": query,
            "entities": [],
            "relations": [],
            "knowledge_path": [],
        }
    if settings.llm_graph_builder_direct:
        return _query_graph_direct_multi([query])
    if settings.llm_graph_builder_mode.lower() == "native":
        return _query_graph_native(query)
    return _query_graph_json(query)


def list_graph_sources() -> dict[str, Any]:
    if not settings.llm_graph_builder_enabled:
        return {"status": "ok", "sources": []}
    mode = settings.llm_graph_builder_mode.lower()
    if mode == "local":
        return _list_graph_sources_local()
    if mode != "native":
        return {"status": "ok", "sources": []}

    credentials = _require_native_credentials()
    try:
        source_payload, _ = _request_with_fallback(
            method="POST",
            base_url=settings.llm_graph_builder_base_url,
            primary_path="/sources_list",
            fallback_paths=["/api/sources_list"],
            timeout_sec=settings.llm_graph_builder_timeout_sec,
            form_payload=credentials,
        )
    except GraphAdapterError as exc:
        if _is_missing_apoc_error(exc.message):
            return {"status": "ok", "sources": []}
        raise
    source_status = str(source_payload.get("status") or "").lower()
    if source_status != "success":
        message = source_payload.get("error") or source_payload.get("message") or "sources_list failed"
        raise GraphAdapterError(f"llm-graph-builder sources_list failed: {message}")
    return {
        "status": "ok",
        "sources": _to_list(source_payload.get("data")),
    }


