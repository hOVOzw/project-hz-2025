from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from pathlib import Path
import os
import json

from app.ingest import build_chunks, extract_document_pages, supported_document_extensions, supported_document_extensions_text
from app.llm.embedding_client import embed_texts
from app.rag import save_doc_index

router = APIRouter()


class IngestResponse(BaseModel):
    status: str
    doc_id: int
    chunks: int
    message: str


def _project_root() -> Path:
    # Try to find repo root robustly (look for AGENTS.md or data/ directory)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "AGENTS.md").exists():
            return parent
        if (parent / "data").exists():
            return parent
    # Fallback to 4 levels up: backend-ai/app/api/routes -> project root
    return here.parents[4]


def _resolve_file_path(file_path: str) -> Path:
    path = Path(file_path)
    if path.is_absolute():
        return path
    # Common cases:
    # - Spring sends "data/uploads/..." relative to repo root
    # - FastAPI may be started from backend-ai/, so relative paths won't resolve
    root = _project_root()
    candidate = (root / file_path).resolve()
    if candidate.exists():
        return candidate
    # Also try one level up from CWD (when started in backend-ai/)
    cwd_candidate = (Path.cwd().resolve().parent / file_path).resolve()
    if cwd_candidate.exists():
        return cwd_candidate
    return path


@router.post("/ingest", response_model=IngestResponse)
async def ingest(request: Request):
    # Accept both snake_case and camelCase to be tolerant of different clients.
    body_bytes = await request.body()
    if not body_bytes:
        detail = {
            "error": "empty body",
            "content_type": request.headers.get("content-type"),
        }
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    try:
        data = json.loads(body_bytes.decode("utf-8", errors="replace"))
    except Exception:
        detail = {
            "error": "invalid json",
            "content_type": request.headers.get("content-type"),
            "body_preview": body_bytes[:200].decode("utf-8", errors="replace"),
        }
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    doc_id = data.get("doc_id") or data.get("docId")
    file_path = data.get("file_path") or data.get("filePath")

    if doc_id is None:
        detail = {"error": "doc_id is required", "received_keys": list(data.keys())}
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)
    if not file_path:
        detail = {"error": "file_path is required", "received_keys": list(data.keys())}
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    path = _resolve_file_path(file_path)

    if not path.exists():
        detail = {
            "error": "file not found",
            "file_path": file_path,
            "resolved": str(path.resolve()),
            "cwd": os.getcwd(),
            "project_root": str(_project_root()),
        }
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    suffix = path.suffix.lower()
    if suffix not in supported_document_extensions():
        detail = {"error": f"unsupported document type; supported: {supported_document_extensions_text()}", "file_path": file_path}
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    try:
        pages = extract_document_pages(path)
    except Exception as exc:
        detail = {"error": "document parse failed", "reason": str(exc), "suffix": suffix}
        print("[ingest] 400", detail)
        raise HTTPException(status_code=400, detail=detail)

    try:
        chunks = build_chunks(int(doc_id), file_path, pages, embed_texts=embed_texts)
    except Exception as exc:
        detail = {"error": "semantic chunking failed", "reason": str(exc)}
        print("[ingest] 502", detail)
        raise HTTPException(status_code=502, detail=detail) from exc
    if not chunks:
        raise HTTPException(status_code=400, detail={"error": "document has no extractable text"})

    save_doc_index(int(doc_id), file_path, chunks)
    return IngestResponse(
        status="ok",
        doc_id=int(doc_id),
        chunks=len(chunks),
        message="ingest complete",
    )
