import csv
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = PROJECT_ROOT / "data" / "amap_raw"
UPLOAD_DATE = datetime.now().strftime("%Y%m%d")
UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads" / UPLOAD_DATE
GENERATED_SQL = PROJECT_ROOT / "sql" / "import_hangzhou_amap_kb.sql"
STATUS_SQL = PROJECT_ROOT / "sql" / "import_hangzhou_amap_kb_status.sql"

MYSQL_EXE = Path("mysql")
MYSQL_DB = "ai_travel_mvp"
MYSQL_USER = os.getenv("MYSQL_USERNAME", "")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
FASTAPI_INGEST_URL = "http://127.0.0.1:8001/ai/ingest"

MAX_DOC_CHARS = 14000


@dataclass
class GeneratedDoc:
    title: str
    relative_path: str
    absolute_path: Path


def slugify(value: str) -> str:
    ascii_value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return ascii_value or "doc"


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    encodings = ("utf-8-sig", "utf-8", "gb18030", "gbk")
    last_error: Exception | None = None
    for encoding in encodings:
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                reader = csv.DictReader(handle)
                rows = [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]
                return list(reader.fieldnames or []), rows
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
    raise RuntimeError(f"failed to decode {path.name}: {last_error}")


def normalize_ws(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def qa_sections(source_name: str, rows: list[dict[str, str]]) -> list[str]:
    sections: list[str] = []
    for index, row in enumerate(rows, start=1):
        question = normalize_ws(row.get("instruction") or row.get("问题") or "")
        answer = normalize_ws(row.get("output") or row.get("回答") or "")
        if not question or not answer:
            continue
        sections.append(
            "\n".join(
                [
                    f"## 条目 {index}",
                    f"- 来源文件：{source_name}",
                    "- 数据类型：杭州文旅问答",
                    "",
                    f"### 问题",
                    question,
                    "",
                    "### 回答",
                    answer,
                ]
            )
        )
    return sections


def poi_section(row: dict[str, str], source_name: str, index: int) -> str | None:
    name = normalize_ws(row.get("景区") or row.get("餐厅名") or "")
    if not name:
        return None
    district = normalize_ws(row.get("区") or "")
    address = normalize_ws(row.get("地址") or "")
    poi_type = normalize_ws(row.get("类型") or "")
    phone = normalize_ws(row.get("电话") or "")
    hours = normalize_ws(row.get("开放时间") or row.get("开放时间2") or "")
    cost = normalize_ws(row.get("人均消费") or "")
    rating = normalize_ws(row.get("分数（5分满分）") or row.get("餐厅评分") or "")
    level = normalize_ws(row.get("级") or "")
    distance = normalize_ws(row.get("距离西湖（米）") or "")

    lines = [
        f"## 条目 {index}：{name}",
        f"- 来源文件：{source_name}",
        "- 数据类型：杭州旅游兴趣点",
    ]
    if district:
        lines.append(f"- 所在区：{district}")
    if address:
        lines.append(f"- 地址：{address}")
    if poi_type:
        lines.append(f"- 类型：{poi_type}")
    if level:
        lines.append(f"- 等级：{level}")
    if phone:
        lines.append(f"- 电话：{phone}")
    if hours:
        lines.append(f"- 开放时间：{hours}")
    if cost:
        lines.append(f"- 参考消费：{cost}")
    if rating:
        lines.append(f"- 评分：{rating}")
    if distance:
        lines.append(f"- 距离西湖：{distance} 米")
    return "\n".join(lines)


def structured_sections(source_name: str, rows: list[dict[str, str]]) -> list[str]:
    sections: list[str] = []
    for index, row in enumerate(rows, start=1):
        section = poi_section(row, source_name, index)
        if section:
            sections.append(section)
    return sections


def pack_sections(title_prefix: str, source_name: str, sections: list[str]) -> list[GeneratedDoc]:
    if not sections:
        return []

    docs: list[GeneratedDoc] = []
    buffer: list[str] = []
    part = 1
    current_chars = 0

    def flush() -> None:
        nonlocal buffer, part, current_chars
        if not buffer:
            return
        title = f"{title_prefix}（第{part}部分）"
        file_name = f"{slugify(title_prefix)}-part-{part:02d}.md"
        absolute_path = UPLOAD_DIR / file_name
        relative_path = absolute_path.relative_to(PROJECT_ROOT).as_posix()
        body = "\n\n".join(
            [
                f"# {title}",
                f"- 来源文件：{source_name}",
                "- 城市：杭州市",
                f"- 导入时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "",
                *buffer,
            ]
        ).strip() + "\n"
        absolute_path.write_text(body, encoding="utf-8")
        docs.append(GeneratedDoc(title=title, relative_path=relative_path, absolute_path=absolute_path))
        part += 1
        buffer = []
        current_chars = 0

    for section in sections:
        section_chars = len(section)
        if buffer and current_chars + section_chars + 2 > MAX_DOC_CHARS:
            flush()
        buffer.append(section)
        current_chars += section_chars + (2 if current_chars else 0)

    flush()
    return docs


def build_docs() -> list[GeneratedDoc]:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    docs: list[GeneratedDoc] = []

    csv_files = sorted({*SOURCE_DIR.glob("*.CSV"), *SOURCE_DIR.glob("*.csv")}, key=lambda item: item.name.lower())
    for path in csv_files:
        headers, rows = read_csv_rows(path)
        header_set = {normalize_ws(name) for name in headers}
        source_name = path.name
        if {"instruction", "output"}.issubset(header_set) or {"问题", "回答"}.issubset(header_set):
            sections = qa_sections(source_name, rows)
            title_prefix = f"杭州高德知识库-{path.stem}"
            docs.extend(pack_sections(title_prefix, source_name, sections))
        else:
            sections = structured_sections(source_name, rows)
            title_prefix = f"杭州高德知识库-{path.stem}"
            docs.extend(pack_sections(title_prefix, source_name, sections))
    return docs


def sql_quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def mysql_run_sql_file(sql_path: Path) -> str:
    sql_text = sql_path.read_text(encoding="utf-8")
    cmd = [
        str(MYSQL_EXE),
        f"-u{MYSQL_USER}",
        f"-p{MYSQL_PASSWORD}",
        MYSQL_DB,
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
        "--skip-column-names",
    ]
    result = subprocess.run(
        cmd,
        input=sql_text,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def mysql_query(sql: str) -> list[list[str]]:
    cmd = [
        str(MYSQL_EXE),
        f"-u{MYSQL_USER}",
        f"-p{MYSQL_PASSWORD}",
        MYSQL_DB,
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
        "--skip-column-names",
        "--execute",
        sql,
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return [line.split("\t") for line in lines]


def resolve_admin_id() -> int:
    rows = mysql_query(
        "SELECT admin_id FROM admin WHERE username = 'admin' ORDER BY admin_id ASC LIMIT 1;"
    )
    if rows:
        return int(rows[0][0])
    fallback = mysql_query("SELECT admin_id FROM admin ORDER BY admin_id ASC LIMIT 1;")
    if fallback:
        return int(fallback[0][0])
    raise RuntimeError("no admin user found in MySQL")


def write_insert_sql(docs: Iterable[GeneratedDoc], admin_id: int) -> None:
    docs = list(docs)
    quoted_paths = ", ".join(sql_quote(doc.relative_path) for doc in docs)
    lines = [
        "USE `ai_travel_mvp`;",
        "START TRANSACTION;",
        f"DELETE FROM `kb_document` WHERE `file_path` IN ({quoted_paths});",
    ]
    for doc in docs:
        lines.append(
            "INSERT INTO `kb_document` "
            "(`admin_id`, `title`, `file_path`, `content`, `upload_time`, `status`, `error_message`) "
            f"VALUES ({admin_id}, {sql_quote(doc.title)}, {sql_quote(doc.relative_path)}, NULL, NOW(), 0, NULL);"
        )
    lines.append("COMMIT;")
    GENERATED_SQL.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fetch_doc_ids(docs: Iterable[GeneratedDoc]) -> dict[str, int]:
    docs = list(docs)
    quoted_paths = ", ".join(sql_quote(doc.relative_path) for doc in docs)
    rows = mysql_query(
        "SELECT doc_id, file_path "
        f"FROM kb_document WHERE file_path IN ({quoted_paths}) "
        "ORDER BY doc_id ASC;"
    )
    return {file_path: int(doc_id) for doc_id, file_path in rows}


def ingest_doc(doc_id: int, relative_path: str) -> tuple[int, str]:
    session = requests.Session()
    session.trust_env = False
    response = session.post(
        FASTAPI_INGEST_URL,
        json={"doc_id": doc_id, "file_path": relative_path},
        timeout=1200,
    )
    if response.ok:
        return 1, ""
    try:
        payload = response.json()
        detail = payload.get("detail")
        message = json.dumps(detail, ensure_ascii=False) if isinstance(detail, (dict, list)) else str(detail)
    except ValueError:
        message = response.text
    return 3, message[:900]


def write_status_sql(status_rows: list[tuple[int, int, str]]) -> None:
    lines = ["USE `ai_travel_mvp`;", "START TRANSACTION;"]
    for doc_id, status, error_message in status_rows:
        if error_message:
            lines.append(
                "UPDATE `kb_document` "
                f"SET `status` = {status}, `error_message` = {sql_quote(error_message)} "
                f"WHERE `doc_id` = {doc_id};"
            )
        else:
            lines.append(
                "UPDATE `kb_document` "
                f"SET `status` = {status}, `error_message` = NULL "
                f"WHERE `doc_id` = {doc_id};"
            )
    lines.extend(["COMMIT;"])
    STATUS_SQL.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    if not SOURCE_DIR.exists():
        raise RuntimeError(f"source dir not found: {SOURCE_DIR}")
    if not MYSQL_EXE.exists():
        raise RuntimeError(f"mysql.exe not found: {MYSQL_EXE}")

    docs = build_docs()
    if not docs:
        raise RuntimeError("no documents generated from source CSV files")

    admin_id = resolve_admin_id()
    write_insert_sql(docs, admin_id)
    mysql_run_sql_file(GENERATED_SQL)

    doc_id_map = fetch_doc_ids(docs)
    status_rows: list[tuple[int, int, str]] = []
    summary: list[dict[str, str | int]] = []
    for doc in docs:
        doc_id = doc_id_map.get(doc.relative_path)
        if not doc_id:
            status_rows.append((0, 3, f"kb_document row not found for {doc.relative_path}"))
            continue
        status, error = ingest_doc(doc_id, doc.relative_path)
        status_rows.append((doc_id, status, error))
        summary.append(
            {
                "doc_id": doc_id,
                "title": doc.title,
                "file_path": doc.relative_path,
                "status": status,
                "error": error,
            }
        )

    valid_status_rows = [row for row in status_rows if row[0] > 0]
    write_status_sql(valid_status_rows)
    mysql_run_sql_file(STATUS_SQL)

    print(json.dumps({"generated_docs": len(docs), "results": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
