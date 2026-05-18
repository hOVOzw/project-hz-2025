"""按session_id分组保存对话到本地JSON，支持最近N轮历史读取。"""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _memory_dir() -> Path:
    """Resolve the conversations data directory."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "data").exists():
            return parent / "data" / "conversations"
    return here.parents[3] / "data" / "conversations"


def _session_path(session_id: str) -> Path:
    _memory_dir().mkdir(parents=True, exist_ok=True)
    return _memory_dir() / f"{session_id}.json"


_lock = threading.Lock()


def load_session(session_id: str) -> List[Dict[str, Any]]:
    """Load all turns for a session. Returns empty list if session does not exist."""
    path = _session_path(session_id)
    with _lock:
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []


def save_turn(
    session_id: str,
    *,
    user_message: str,
    rewritten_query: str = "",
    assistant_answer: str = "",
    retrieved_sources: Optional[List[Dict]] = None,
    retrieved_entities: Optional[List[Dict]] = None,
    retrieved_relations: Optional[List[Dict]] = None,
    retrieved_communities: Optional[List[Dict]] = None,
) -> Dict[str, Any]:
    """Append a turn to the session file and return it."""
    turn = {
        "user_message": user_message,
        "rewritten_query": rewritten_query,
        "assistant_answer": assistant_answer,
        "retrieved_sources": retrieved_sources or [],
        "retrieved_entities": retrieved_entities or [],
        "retrieved_relations": retrieved_relations or [],
        "retrieved_communities": retrieved_communities or [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": "",
    }
    path = _session_path(session_id)
    with _lock:
        history = load_session(session_id)
        history.append(turn)
        path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return turn


def recent_history(session_id: str, turns: int = 5) -> List[Dict[str, Any]]:
    """Return the last N turns from a session, newest last."""
    all_turns = load_session(session_id)
    return all_turns[-max(1, turns):]


def delete_session(session_id: str) -> bool:
    """Remove a session file. Returns True if it existed."""
    path = _session_path(session_id)
    with _lock:
        if path.exists():
            path.unlink()
            return True
    return False


def list_sessions() -> List[str]:
    """Return all known session IDs (without file extension)."""
    directory = _memory_dir()
    if not directory.exists():
        return []
    return sorted(
        fname.stem for fname in directory.glob("*.json") if fname.is_file()
    )
