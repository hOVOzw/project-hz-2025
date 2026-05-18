import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from app.utils.text_encoding import repair_nested


_CHUNK_CACHE_SIGNATURE: tuple[tuple[str, int, int], ...] | None = None
_CHUNK_CACHE: List[Dict] | None = None


def project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "AGENTS.md").exists():
            return parent
        if (parent / "data").exists():
            return parent
    return here.parents[3]


def index_dir() -> Path:
    target = project_root() / "data" / "faiss_index"
    target.mkdir(parents=True, exist_ok=True)
    return target


def _doc_index_path(doc_id: int) -> Path:
    return index_dir() / f"doc_{doc_id}.json"


def save_doc_index(doc_id: int, file_path: str, chunks: List[Dict]) -> Dict:
    payload = {
        "doc_id": doc_id,
        "file_path": file_path,
        "chunk_count": len(chunks),
        "index_version": 2,
        "updated_at": datetime.utcnow().isoformat() + "Z",
        "chunks": chunks,
    }
    path = _doc_index_path(doc_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    clear_index_cache()
    return payload


def load_doc_index(doc_id: int) -> Dict | None:
    path = _doc_index_path(doc_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def delete_doc_index(doc_id: int) -> bool:
    path = _doc_index_path(doc_id)
    if not path.exists():
        return False
    path.unlink()
    clear_index_cache()
    return True


def _index_signature() -> tuple[tuple[str, int, int], ...]:
    signature: list[tuple[str, int, int]] = []
    for path in sorted(index_dir().glob("doc_*.json")):
        try:
            stat = path.stat()
        except OSError:
            continue
        signature.append((path.name, stat.st_mtime_ns, stat.st_size))
    return tuple(signature)


def clear_index_cache() -> None:
    global _CHUNK_CACHE_SIGNATURE, _CHUNK_CACHE
    _CHUNK_CACHE_SIGNATURE = None
    _CHUNK_CACHE = None


def load_all_chunks(force_reload: bool = False) -> List[Dict]:
    global _CHUNK_CACHE_SIGNATURE, _CHUNK_CACHE
    signature = _index_signature()
    if not force_reload and _CHUNK_CACHE is not None and _CHUNK_CACHE_SIGNATURE == signature:
        return list(_CHUNK_CACHE)

    chunks: List[Dict] = []
    for path in sorted(index_dir().glob("doc_*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        for chunk in payload.get("chunks", []):
            if isinstance(chunk, dict):
                chunks.append(repair_nested(chunk))
    _CHUNK_CACHE_SIGNATURE = signature
    _CHUNK_CACHE = chunks
    return list(chunks)


def get_index_stats() -> Dict:
    documents: list[dict] = []
    total_chunks = 0
    corrupted_files: list[str] = []

    for path in sorted(index_dir().glob("doc_*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            corrupted_files.append(path.name)
            continue

        chunks = payload.get("chunks", [])
        chunk_count = len(chunks) if isinstance(chunks, list) else 0
        total_chunks += chunk_count
        documents.append(
            {
                "doc_id": payload.get("doc_id"),
                "file_path": payload.get("file_path"),
                "chunk_count": chunk_count,
                "index_version": payload.get("index_version", 1),
                "updated_at": payload.get("updated_at"),
                "index_file": path.name,
            }
        )

    return {
        "index_dir": str(index_dir()),
        "index_version": 2,
        "document_count": len(documents),
        "chunk_count": total_chunks,
        "corrupted_files": corrupted_files,
        "documents": documents,
    }
