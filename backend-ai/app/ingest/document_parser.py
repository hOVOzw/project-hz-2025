from __future__ import annotations

import csv
import json
import re
import zipfile
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from typing import Dict, Iterable, List
from xml.etree import ElementTree

from app.core.config import settings
from app.ingest.pdf_parser import extract_pdf_pages
from app.ingest.text_parser import extract_text_pages, read_text


SUPPORTED_DOCUMENT_EXTENSIONS = {
    ".pdf",
    ".md",
    ".markdown",
    ".txt",
    ".csv",
    ".tsv",
    ".json",
    ".jsonl",
    ".html",
    ".htm",
    ".docx",
    ".xlsx",
}


class DocumentParseError(ValueError):
    pass


SKIPPED_TABLE_COLUMNS = {
    "photos_json",
    "search_hits_json",
    "raw_search_json",
    "raw_detail_json",
}


def supported_document_extensions() -> set[str]:
    return set(SUPPORTED_DOCUMENT_EXTENSIONS)


def supported_document_extensions_text() -> str:
    return ", ".join(sorted(SUPPORTED_DOCUMENT_EXTENSIONS))


def extract_document_pages(path: Path) -> List[Dict]:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise DocumentParseError(f"unsupported document type: {suffix}")
    if suffix == ".pdf":
        return extract_pdf_pages(path)
    if suffix in {".md", ".markdown", ".txt"}:
        return extract_text_pages(path)
    if suffix in {".csv", ".tsv"}:
        return extract_table_pages(path, delimiter="\t" if suffix == ".tsv" else ",")
    if suffix in {".json", ".jsonl"}:
        return extract_json_pages(path, jsonl=suffix == ".jsonl")
    if suffix in {".html", ".htm"}:
        return extract_html_pages(path)
    if suffix == ".docx":
        return extract_docx_pages(path)
    if suffix == ".xlsx":
        return extract_xlsx_pages(path)
    raise DocumentParseError(f"unsupported document type: {suffix}")


def _legacy_extract_table_pages(path: Path, delimiter: str = ",", rows_per_page: int = 80) -> List[Dict]:
    text = read_text(path)
    rows = list(csv.reader(text.splitlines(), delimiter=delimiter))
    if not rows:
        return []

    header = [cell.strip() for cell in rows[0]]
    has_header = any(header)
    body_rows = rows[1:] if has_header else rows
    pages: List[Dict] = []

    for page_no, batch in enumerate(_batched(body_rows, rows_per_page), start=1):
        lines: list[str] = []
        if has_header:
            lines.append("字段：" + "，".join(cell for cell in header if cell))
        for row_index, row in enumerate(batch, start=(page_no - 1) * rows_per_page + 1):
            cells = [cell.strip() for cell in row]
            if not any(cells):
                continue
            if has_header:
                pairs = [
                    f"{name}: {value}"
                    for name, value in zip(header, cells)
                    if name and value
                ]
                line = f"第 {row_index} 条：" + "；".join(pairs)
            else:
                line = f"第 {row_index} 条：" + "；".join(cells)
            lines.append(line)
        page_text = "\n".join(lines).strip()
        if page_text:
            pages.append({"page": page_no, "text": page_text})
    return pages


def extract_json_pages(path: Path, jsonl: bool = False, items_per_page: int = 40) -> List[Dict]:
    text = read_text(path)
    if jsonl:
        items = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        data = json.loads(text)
        items = data if isinstance(data, list) else [data]

    pages: List[Dict] = []
    for page_no, batch in enumerate(_batched(items, items_per_page), start=1):
        lines = [_json_item_to_text(item, index) for index, item in enumerate(batch, start=1)]
        page_text = "\n\n".join(line for line in lines if line).strip()
        if page_text:
            pages.append({"page": page_no, "text": page_text})
    return pages


def extract_html_pages(path: Path) -> List[Dict]:
    parser = _TextHTMLParser()
    parser.feed(read_text(path))
    text = parser.text()
    return _text_to_pages(text)


def extract_docx_pages(path: Path) -> List[Dict]:
    try:
        from docx import Document
    except ImportError as exc:
        raise DocumentParseError("python-docx is required to parse docx files") from exc

    document = Document(str(path))
    blocks: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            blocks.append(text)
    for table_index, table in enumerate(document.tables, start=1):
        rows: list[str] = [f"表格 {table_index}"]
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows.append(" | ".join(cells))
        if len(rows) > 1:
            blocks.append("\n".join(rows))
    return _text_to_pages("\n\n".join(blocks))


def extract_xlsx_pages(path: Path, rows_per_page: int = 80) -> List[Dict]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise DocumentParseError("openpyxl is required to parse xlsx files") from exc

    workbook = load_workbook(filename=str(path), read_only=True, data_only=True)
    pages: List[Dict] = []
    page_no = 1
    try:
        for sheet in workbook.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            header = [str(value).strip() if value is not None else "" for value in rows[0]]
            body_rows = rows[1:] if any(header) else rows
            for batch in _batched(body_rows, rows_per_page):
                lines = [f"工作表：{sheet.title}"]
                if any(header):
                    lines.append("字段：" + "，".join(cell for cell in header if cell))
                for row in batch:
                    cells = [str(value).strip() if value is not None else "" for value in row]
                    if not any(cells):
                        continue
                    if any(header):
                        pairs = [
                            f"{name}: {value}"
                            for name, value in zip(header, cells)
                            if name and value
                        ]
                        lines.append("；".join(pairs))
                    else:
                        lines.append("；".join(cell for cell in cells if cell))
                page_text = "\n".join(lines).strip()
                if page_text:
                    pages.append({"page": page_no, "text": page_text})
                    page_no += 1
    finally:
        workbook.close()
    return pages


def is_probably_xlsx(path: Path) -> bool:
    if path.suffix.lower() != ".xlsx":
        return False
    return zipfile.is_zipfile(path)


def _json_item_to_text(item: object, index: int) -> str:
    if isinstance(item, dict):
        pairs = [f"{key}: {_compact_json_value(value)}" for key, value in item.items()]
        return f"第 {index} 条：" + "；".join(pairs)
    return f"第 {index} 条：{_compact_json_value(item)}"


def _compact_json_value(value: object) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return "" if value is None else str(value)


def _text_to_pages(text: str, target_chars: int = 4000) -> List[Dict]:
    normalized = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not normalized:
        return []

    blocks = [block.strip() for block in normalized.split("\n\n") if block.strip()]
    pages: List[Dict] = []
    bucket: list[str] = []
    bucket_chars = 0
    page_no = 1

    for block in blocks:
        next_size = bucket_chars + len(block) + (2 if bucket else 0)
        if bucket and next_size > target_chars:
            pages.append({"page": page_no, "text": "\n\n".join(bucket)})
            page_no += 1
            bucket = [block]
            bucket_chars = len(block)
        else:
            bucket.append(block)
            bucket_chars = next_size
    if bucket:
        pages.append({"page": page_no, "text": "\n\n".join(bucket)})
    return pages


def _batched(items: Iterable, size: int) -> Iterable[list]:
    batch: list = []
    for item in items:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def extract_table_pages(
    path: Path,
    delimiter: str = ",",
    max_cell_chars: int = 300,
) -> List[Dict]:
    text = read_text(path)
    if not text.strip():
        return []

    pages: List[Dict] = []
    reader = csv.DictReader(StringIO(text), delimiter=delimiter)
    if reader.fieldnames:
        for row_index, row in enumerate(reader, start=1):
            row_fields = _dict_row_to_fields(row, max_cell_chars)
            if not row_fields:
                continue
            page_text = _format_table_record(row_index, row_fields)
            embedding_text = _format_embedding_record(row_fields)
            title = _table_record_title(row_fields, row_index)
            pages.append(
                {
                    "page": row_index,
                    "row_index": row_index,
                    "section_title": title,
                    "metadata": {"source": str(path), "row": row_index - 1},
                    "embedding_text": embedding_text,
                    "text": page_text,
                }
            )
        return pages

    for row_index, row in enumerate(csv.reader(text.splitlines(), delimiter=delimiter), start=1):
        row_fields = [
            (f"column_{index}", _compact_table_cell(cell, max_cell_chars))
            for index, cell in enumerate(row, start=1)
            if str(cell or "").strip()
        ]
        if not row_fields:
            continue
        page_text = _format_table_record(row_index, row_fields)
        embedding_text = _format_embedding_record(row_fields)
        if page_text:
            pages.append(
                {
                    "page": row_index,
                    "row_index": row_index,
                    "section_title": f"Record {row_index}",
                    "metadata": {"source": str(path), "row": row_index - 1},
                    "embedding_text": embedding_text,
                    "text": page_text,
                }
            )
    return pages


def _dict_row_to_fields(row: dict, max_cell_chars: int) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    for raw_name, raw_value in row.items():
        if raw_name is None:
            continue
        name = _clean_table_column_name(str(raw_name))
        value = _compact_table_cell(str(raw_value or ""), max_cell_chars)
        if _should_keep_table_column(name) and value:
            fields.append((name, value))
    return fields


def _should_keep_table_column(name: str) -> bool:
    normalized = _clean_table_column_name(name).lower()
    if not normalized:
        return False
    if normalized in SKIPPED_TABLE_COLUMNS:
        return False
    return not normalized.startswith("raw_")


def _clean_table_column_name(name: str) -> str:
    return str(name or "").strip().lstrip("\ufeff")


def _format_table_record(row_index: int, row_fields: list[tuple[str, str]]) -> str:
    lines = [f"Record {row_index}"]
    lines.extend(f"{name}: {value}" for name, value in row_fields if name and value)
    return "\n".join(lines).strip()


def _format_embedding_record(row_fields: list[tuple[str, str]]) -> str:
    wanted = {name.lower() for name in settings.structured_embedding_columns}
    selected = [(name, value) for name, value in row_fields if name.lower() in wanted]
    if not selected:
        selected = row_fields
    max_chars = max(32, int(settings.structured_embedding_max_cell_chars))
    return "\n".join(
        f"{name}: {_compact_table_cell(value, max_chars)}"
        for name, value in selected
        if name and value
    ).strip()


def _table_record_title(row_fields: list[tuple[str, str]], row_index: int) -> str:
    values = {name.lower(): value for name, value in row_fields}
    for key in ("name", "title", "景点名称", "名称"):
        value = values.get(key.lower())
        if value:
            return value[:80]
    return f"Record {row_index}"


def _compact_table_cell(value: str, max_chars: int) -> str:
    compacted = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(compacted) <= max_chars:
        return compacted
    return compacted[:max_chars].rstrip() + "..."


class _TextHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self._parts.append(text)

    def text(self) -> str:
        return "\n".join(self._parts)
