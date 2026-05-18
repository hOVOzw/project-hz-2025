import json

from fastapi import APIRouter, HTTPException, Request

from app.rag.index_store import delete_doc_index, get_index_stats

router = APIRouter()


@router.get("/index/stats")
async def index_stats():
    stats = get_index_stats()
    stats["index_version"] = 2
    return stats


@router.post("/index/delete")
async def index_delete(request: Request):
    body_bytes = await request.body()
    if not body_bytes:
        raise HTTPException(status_code=400, detail={"error": "empty body"})

    try:
        data = json.loads(body_bytes.decode("utf-8", errors="replace"))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": "invalid json"})

    doc_id = data.get("doc_id") or data.get("docId")
    if doc_id is None:
        raise HTTPException(status_code=400, detail={"error": "doc_id is required"})

    deleted = delete_doc_index(int(doc_id))
    return {"status": "ok", "doc_id": int(doc_id), "deleted": deleted}
