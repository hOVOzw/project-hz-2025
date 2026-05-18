from __future__ import annotations

from typing import Any


_MOJIBAKE_MARKERS = frozenset("ÃÂâæçèéåäöïðñòóúãœšžŸ€")
_CP1252_REVERSE = {
    bytes([value]).decode("cp1252"): value
    for value in range(128, 256)
    if value not in {129, 141, 143, 144, 157}
}


def repair_mojibake(value: str) -> str:
    text = str(value or "")
    if not text or not any(marker in text for marker in _MOJIBAKE_MARKERS):
        return text

    raw = bytearray()
    for char in text:
        codepoint = ord(char)
        if codepoint <= 255:
            raw.append(codepoint)
            continue
        mapped = _CP1252_REVERSE.get(char)
        if mapped is None:
            return text
        raw.append(mapped)

    try:
        repaired = raw.decode("utf-8")
    except UnicodeDecodeError:
        return text

    if _score_repaired_text(repaired) > _score_repaired_text(text):
        return repaired
    return text


def repair_nested(value: Any) -> Any:
    if isinstance(value, str):
        return repair_mojibake(value)
    if isinstance(value, list):
        return [repair_nested(item) for item in value]
    if isinstance(value, tuple):
        return tuple(repair_nested(item) for item in value)
    if isinstance(value, dict):
        return {key: repair_nested(item) for key, item in value.items()}
    return value


def _score_repaired_text(text: str) -> int:
    cjk_count = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    marker_count = sum(1 for char in text if char in _MOJIBAKE_MARKERS)
    return cjk_count * 3 - marker_count * 2
