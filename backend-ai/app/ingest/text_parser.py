from pathlib import Path
from typing import Dict, List


_CANDIDATE_ENCODINGS = ("utf-8-sig", "utf-8", "gb18030", "gbk")


def read_text(path: Path) -> str:
    for encoding in _CANDIDATE_ENCODINGS:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def extract_text_pages(text_path: Path, target_chars: int = 4000) -> List[Dict]:
    raw_text = read_text(text_path)
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    blocks = [block.strip() for block in normalized.split("\n\n") if block.strip()]
    if not blocks:
        return [{"page": 1, "text": normalized}]

    pages: List[Dict] = []
    bucket: List[str] = []
    bucket_chars = 0
    page_no = 1

    for block in blocks:
        block_chars = len(block)
        if bucket and bucket_chars + block_chars + 2 > target_chars:
            pages.append({"page": page_no, "text": "\n\n".join(bucket)})
            page_no += 1
            bucket = [block]
            bucket_chars = block_chars
            continue
        bucket.append(block)
        bucket_chars += block_chars + (2 if bucket_chars else 0)

    if bucket:
        pages.append({"page": page_no, "text": "\n\n".join(bucket)})

    return pages
