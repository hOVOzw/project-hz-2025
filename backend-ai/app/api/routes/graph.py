import shutil
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Body, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.graph import GraphAdapterError, build_graph, build_graph_from_file, list_graph_sources, query_graph, query_neighbours
from app.rag.index_store import load_doc_index, project_root

router = APIRouter()


class GraphBuildRequest(BaseModel):
    doc_id: int | None = None
    docId: int | None = None
    force: bool = False


class GraphBuildResponse(BaseModel):
    status: str
    doc_id: int
    source_name: str | None = None
    entities: int
    relations: int
    message: str


class GraphFileBuildRequest(BaseModel):
    file_path: str = Field(min_length=1)
    force: bool = False


class GraphQueryRequest(BaseModel):
    query: str = Field(min_length=1)


class GraphQueryResponse(BaseModel):
    status: str
    query: str
    entities: list[dict]
    relations: list[dict]
    knowledge_path: list[str]


@router.post("/graph/build", response_model=GraphBuildResponse)
def graph_build(req: GraphBuildRequest):
    doc_id = req.doc_id if req.doc_id is not None else req.docId
    if doc_id is None:
        raise HTTPException(status_code=400, detail="doc_id is required")
    if doc_id <= 0:
        raise HTTPException(status_code=400, detail="doc_id must be positive")

    index = load_doc_index(int(doc_id))
    if index is None:
        raise HTTPException(status_code=400, detail="doc is not ingested yet")

    try:
        payload = build_graph(int(doc_id), index, force_rebuild=req.force)
    except GraphAdapterError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc

    return GraphBuildResponse(**payload)


@router.post("/graph/build/file", response_model=GraphBuildResponse)
def graph_build_file(req: GraphFileBuildRequest):
    file_path = req.file_path.strip()
    if not file_path:
        raise HTTPException(status_code=400, detail="file_path is required")

    try:
        payload = build_graph_from_file(file_path, force_rebuild=req.force)
    except GraphAdapterError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc

    return GraphBuildResponse(**payload)


@router.post("/graph/build/upload", response_model=GraphBuildResponse)
def graph_build_upload(file: UploadFile, force: bool = Form(False)):
    """Upload a file and build its graph in one step (local mode, no Java needed)."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename required")

    # Save to graph_uploads
    date_part = date.today().strftime("%Y%m%d")
    dest_dir = project_root() / "data" / "graph_uploads" / date_part
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{uuid.uuid4().hex}{Path(file.filename).suffix}"

    try:
        with dest_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"file save failed: {exc}") from exc

    # Build graph from the saved file
    relative = str(dest_path.relative_to(project_root())).replace("\\", "/")
    try:
        payload = build_graph_from_file(relative, force_rebuild=force)
    except GraphAdapterError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc

    return GraphBuildResponse(**payload)


class GraphDeleteRequest(BaseModel):
    doc_id: int


@router.post("/graph/delete")
def graph_delete(req: GraphDeleteRequest):
    """Delete Neo4j graph data for a specific document."""
    from app.graph.graph_extractor import delete_graph_for_doc
    removed = delete_graph_for_doc(req.doc_id)
    return {"status": "ok", "doc_id": req.doc_id, "removed": removed}


@router.post("/graph/sources")
def graph_sources():
    try:
        return list_graph_sources()
    except GraphAdapterError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc


@router.post("/graph/query", response_model=GraphQueryResponse)
def graph_query(req: GraphQueryRequest):
    text = req.query.strip()
    if not text:
        raise HTTPException(status_code=400, detail="query is required")

    try:
        payload = query_graph(text)
    except GraphAdapterError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc
    return GraphQueryResponse(**payload)


@router.post("/graph/expand", response_model=GraphQueryResponse)
def graph_expand(req: dict):
    entity_id = (req or {}).get("entity_id", "")
    entity_type = (req or {}).get("entity_type", "")
    if not entity_id:
        raise HTTPException(status_code=400, detail="entity_id is required")

    try:
        payload = query_neighbours(entity_id, entity_type)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Map to same response format
    return GraphQueryResponse(
        status=payload.get("status", "error"),
        query=entity_id,
        entities=payload.get("entities", []),
        relations=payload.get("relations", []),
        knowledge_path=[],
    )
