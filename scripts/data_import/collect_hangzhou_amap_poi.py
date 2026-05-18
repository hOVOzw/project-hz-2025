from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen


DISTRICT_URL = "https://restapi.amap.com/v3/config/district"
PLACE_TEXT_URL = "https://restapi.amap.com/v5/place/text"
PLACE_DETAIL_URL = "https://restapi.amap.com/v5/place/detail"
DEFAULT_DETAIL_FIELDS = "business,children,indoor,navi,photos"
DEFAULT_PAGE_SIZE = 20
DEFAULT_PAGE_LIMIT = 10
QPS_LIMIT_INFOCODES = {"10021"}
DAILY_LIMIT_INFOCODES = {"10044"}


class AMapDailyLimitError(RuntimeError):
    pass


@dataclass
class Region:
    name: str
    adcode: str
    level: str


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[2]
    default_output_dir = root / "data" / "temp" / "amap" / "hangzhou_poi"
    default_sql_output = root / "sql" / "generated" / "hangzhou_tourism_poi_seed.sql"
    default_config = Path(__file__).with_name("hangzhou_amap_categories.json")

    parser = argparse.ArgumentParser(description="Collect Hangzhou tourism POI data from AMap Web Service API.")
    parser.add_argument("--key", default=os.getenv("AMAP_WEB_SERVICE_KEY", ""), help="AMap Web Service API key.")
    parser.add_argument("--config", default=str(default_config), help="Category config JSON path.")
    parser.add_argument("--output-dir", default=str(default_output_dir), help="Output directory for raw and normalized data.")
    parser.add_argument("--sql-output", default=str(default_sql_output), help="Generated SQL output path.")
    parser.add_argument("--page-size", type=int, default=DEFAULT_PAGE_SIZE, help="Page size for text search.")
    parser.add_argument("--page-limit", type=int, default=DEFAULT_PAGE_LIMIT, help="Max page count per query.")
    parser.add_argument("--sleep-seconds", type=float, default=0.5, help="Sleep between API requests.")
    parser.add_argument("--district-adcode", action="append", default=[], help="Only collect specified district adcode. Can be repeated.")
    parser.add_argument("--max-pois", type=int, default=0, help="Limit unique POIs after text search. Use 0 for no limit.")
    parser.add_argument("--no-resume-search", action="store_true", help="Do not reuse saved text-search cache.")
    parser.add_argument("--no-resume-detail", action="store_true", help="Do not reuse saved POI detail cache.")
    parser.add_argument("--skip-detail", action="store_true", help="Skip POI detail enrichment.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.key:
        print("Missing AMap key. Set --key or AMAP_WEB_SERVICE_KEY.", file=sys.stderr)
        return 1

    config_path = Path(args.config)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    city_name = str(config["city"]["name"])
    city_adcode = str(config["city"]["adcode"])
    categories = config["categories"]

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    Path(args.sql_output).parent.mkdir(parents=True, exist_ok=True)

    regions = fetch_hangzhou_regions(args.key, city_name, city_adcode)
    if args.district_adcode:
        allow = set(args.district_adcode)
        regions = [region for region in regions if region.adcode in allow]

    search_cache_path = output_dir / "text_search_cache.json"
    text_hits, query_log, completed_queries = (
        ({}, [], set()) if args.no_resume_search else load_search_cache(search_cache_path)
    )

    for region in regions:
        for category in categories:
            for keyword in category["keywords"]:
                query_key = make_query_key(region, category, keyword)
                if query_key in completed_queries:
                    continue
                result = fetch_text_pages(
                    key=args.key,
                    keyword=keyword,
                    region=region,
                    category=category,
                    page_size=args.page_size,
                    page_limit=args.page_limit,
                    sleep_seconds=args.sleep_seconds,
                )
                query_log.append(result["query"])
                for poi in result["pois"]:
                    merge_text_hit(text_hits, poi, category_label=category["label"], keyword=keyword, region_name=region.name)
                completed_queries.add(query_key)
                save_search_cache(search_cache_path, text_hits, query_log, completed_queries)
                print(
                    "Fetched search {region}/{keyword}: {count} POIs; unique={unique}; queries={queries}".format(
                        region=region.name,
                        keyword=keyword,
                        count=len(result["pois"]),
                        unique=len(text_hits),
                        queries=len(completed_queries),
                    )
                )
                time.sleep(args.sleep_seconds)

    if args.max_pois > 0 and len(text_hits) > args.max_pois:
        text_hits = dict(sorted(text_hits.items(), key=lambda item: str(item[1]["search_poi"].get("name") or item[0]))[: args.max_pois])

    detail_map: dict[str, dict[str, Any]] = {}
    if not args.skip_detail:
        detail_cache_path = output_dir / "detail_cache.json"
        detail_map = {} if args.no_resume_detail else load_detail_cache(detail_cache_path)
        poi_ids = sorted(text_hits.keys())
        for index, poi_id in enumerate(poi_ids, start=1):
            if poi_id in detail_map:
                continue
            try:
                detail_map[poi_id] = fetch_detail(args.key, poi_id, args.sleep_seconds)
            except AMapDailyLimitError as exc:
                print(f"AMap daily query limit reached: {exc}. Writing partial detail-enriched outputs.")
                break
            append_detail_cache(detail_cache_path.with_suffix(".jsonl"), poi_id, detail_map[poi_id])
            if index % 50 == 0 or index == len(poi_ids):
                print(f"Fetched detail for {index}/{len(poi_ids)} POIs; cached={len(detail_map)}")
        save_detail_cache(detail_cache_path, detail_map)

    normalized_rows = build_rows(text_hits, detail_map)
    write_outputs(output_dir, query_log, text_hits, normalized_rows)
    write_sql(Path(args.sql_output), normalized_rows)
    write_summary(output_dir, city_name, city_adcode, regions, categories, query_log, normalized_rows, args.skip_detail, len(detail_map))

    print(f"Collected {len(normalized_rows)} Hangzhou POIs")
    print(f"Output directory: {output_dir}")
    print(f"SQL file: {args.sql_output}")
    return 0


def fetch_hangzhou_regions(key: str, city_name: str, city_adcode: str) -> list[Region]:
    payload = request_json(
        DISTRICT_URL,
        {
            "key": key,
            "keywords": city_name,
            "subdistrict": 1,
            "extensions": "base",
        },
    )
    ensure_amap_success(payload, "district")
    districts = payload.get("districts") or []
    if not districts:
        raise RuntimeError("No district data returned for Hangzhou.")

    root = districts[0]
    regions = [
        Region(name=str(root.get("name") or city_name), adcode=str(root.get("adcode") or city_adcode), level=str(root.get("level") or "city"))
    ]
    for district in root.get("districts") or []:
        regions.append(
            Region(
                name=str(district.get("name") or ""),
                adcode=str(district.get("adcode") or ""),
                level=str(district.get("level") or "district"),
            )
        )
    return [region for region in regions if region.adcode]


def fetch_text_pages(
    *,
    key: str,
    keyword: str,
    region: Region,
    category: dict[str, Any],
    page_size: int,
    page_limit: int,
    sleep_seconds: float,
) -> dict[str, Any]:
    pois: list[dict[str, Any]] = []
    total_count = 0
    total_pages = 0

    types = category.get("types") or []
    type_query = "|".join(types)

    for page_num in range(1, page_limit + 1):
        payload = request_json(
            PLACE_TEXT_URL,
            {
                "key": key,
                "keywords": keyword,
                "types": type_query,
                "region": region.adcode,
                "city_limit": "true",
                "page_size": page_size,
                "page_num": page_num,
                "output": "JSON",
            },
        )
        ensure_amap_success(payload, f"text:{region.adcode}:{keyword}:{page_num}")
        page_pois = payload.get("pois") or []
        total_count = parse_int(payload.get("count"))
        total_pages = min(page_limit, max(1, math.ceil(total_count / max(1, page_size)))) if total_count else page_num
        pois.extend(page_pois)
        if not page_pois or page_num >= total_pages:
            break
        time.sleep(sleep_seconds)

    return {
        "query": {
            "region_name": region.name,
            "region_adcode": region.adcode,
            "keyword": keyword,
            "category_id": category["id"],
            "category_label": category["label"],
            "total_count": total_count,
            "fetched_count": len(pois),
            "page_size": page_size,
            "page_limit": page_limit,
        },
        "pois": pois,
    }


def fetch_detail(key: str, poi_id: str, sleep_seconds: float) -> dict[str, Any]:
    payload = request_json(
        PLACE_DETAIL_URL,
        {
            "key": key,
            "id": poi_id,
            "show_fields": DEFAULT_DETAIL_FIELDS,
            "output": "JSON",
        },
    )
    ensure_amap_success(payload, f"detail:{poi_id}")
    time.sleep(sleep_seconds)
    pois = payload.get("pois") or []
    if isinstance(pois, list) and pois:
        return pois[0]
    if isinstance(pois, dict):
        return pois
    return {}


def load_detail_cache(path: Path) -> dict[str, dict[str, Any]]:
    detail_map: dict[str, dict[str, Any]] = {}
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = {}
        if isinstance(payload, dict):
            detail_map.update({str(key): value for key, value in payload.items() if isinstance(value, dict)})

    jsonl_path = path.with_suffix(".jsonl")
    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            poi_id = str(item.get("poi_id") or "").strip()
            detail = item.get("detail")
            if poi_id and isinstance(detail, dict):
                detail_map[poi_id] = detail
    return detail_map


def save_detail_cache(path: Path, detail_map: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temp_path.write_text(json.dumps(detail_map, ensure_ascii=False, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            temp_path.replace(path)
            return
        except PermissionError:
            time.sleep(0.5 * (attempt + 1))
    path.with_suffix(".fallback.json").write_text(json.dumps(detail_map, ensure_ascii=False, indent=2), encoding="utf-8")


def append_detail_cache(path: Path, poi_id: str, detail: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"poi_id": poi_id, "detail": detail}, ensure_ascii=False) + "\n")


def make_query_key(region: Region, category: dict[str, Any], keyword: str) -> str:
    return f"{region.adcode}|{category['id']}|{keyword}"


def serialize_text_hits(text_hits: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    serialized: dict[str, dict[str, Any]] = {}
    for poi_id, bundle in text_hits.items():
        serialized[poi_id] = {
            "search_poi": bundle["search_poi"],
            "search_hits": bundle["search_hits"],
            "category_labels": sorted(bundle["category_labels"]),
            "keyword_hits": sorted(bundle["keyword_hits"]),
            "regions": sorted(bundle["regions"]),
        }
    return serialized


def deserialize_text_hits(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    text_hits: dict[str, dict[str, Any]] = {}
    for poi_id, bundle in payload.items():
        if not isinstance(bundle, dict):
            continue
        text_hits[str(poi_id)] = {
            "search_poi": bundle.get("search_poi") or {},
            "search_hits": bundle.get("search_hits") or [],
            "category_labels": set(bundle.get("category_labels") or []),
            "keyword_hits": set(bundle.get("keyword_hits") or []),
            "regions": set(bundle.get("regions") or []),
        }
    return text_hits


def load_search_cache(path: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], set[str]]:
    if not path.exists():
        return {}, [], set()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}, [], set()
    if not isinstance(payload, dict):
        return {}, [], set()
    return (
        deserialize_text_hits(payload.get("text_hits") or {}),
        list(payload.get("query_log") or []),
        set(str(item) for item in payload.get("completed_queries") or []),
    )


def save_search_cache(
    path: Path,
    text_hits: dict[str, dict[str, Any]],
    query_log: list[dict[str, Any]],
    completed_queries: set[str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    payload = {
        "text_hits": serialize_text_hits(text_hits),
        "query_log": query_log,
        "completed_queries": sorted(completed_queries),
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def merge_text_hit(store: dict[str, dict[str, Any]], poi: dict[str, Any], *, category_label: str, keyword: str, region_name: str) -> None:
    poi_id = str(poi.get("id") or "").strip()
    if not poi_id:
        return

    record = store.setdefault(
        poi_id,
        {
            "search_poi": poi,
            "search_hits": [],
            "category_labels": set(),
            "keyword_hits": set(),
            "regions": set(),
        },
    )
    record["search_poi"] = choose_more_complete_poi(record["search_poi"], poi)
    record["search_hits"].append(
        {
            "category_label": category_label,
            "keyword": keyword,
            "region_name": region_name,
        }
    )
    record["category_labels"].add(category_label)
    record["keyword_hits"].add(keyword)
    record["regions"].add(region_name)


def choose_more_complete_poi(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    left_score = completeness_score(left)
    right_score = completeness_score(right)
    return right if right_score >= left_score else left


def completeness_score(poi: dict[str, Any]) -> int:
    keys = ["name", "address", "type", "typecode", "adname", "location"]
    return sum(1 for key in keys if poi.get(key))


def build_rows(text_hits: dict[str, dict[str, Any]], detail_map: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for poi_id, bundle in sorted(text_hits.items()):
        search_poi = bundle["search_poi"]
        detail_poi = detail_map.get(poi_id, {})
        merged = merge_poi_data(search_poi, detail_poi)
        longitude, latitude = split_location(merged.get("location"))

        business = merged.get("business")
        business = business if isinstance(business, dict) else {}

        rows.append(
            {
                "poi_id": poi_id,
                "source": "amap",
                "name": string_value(merged.get("name")),
                "category_label": " | ".join(sorted(bundle["category_labels"])),
                "keyword_hits": " | ".join(sorted(bundle["keyword_hits"])),
                "type": string_value(merged.get("type")),
                "typecode": string_value(merged.get("typecode")),
                "province_name": string_value(merged.get("pname")),
                "city_name": string_value(merged.get("cityname")),
                "district_name": string_value(merged.get("adname")),
                "adcode": string_value(merged.get("adcode")),
                "address": string_value(merged.get("address")),
                "longitude": longitude,
                "latitude": latitude,
                "business_area": string_value(business.get("business_area")),
                "alias_name": string_value(business.get("alias") or merged.get("alias")),
                "tag_text": string_value(business.get("tag")),
                "rating": string_value(business.get("rating")),
                "cost_text": string_value(business.get("cost")),
                "business_hours": string_value(business.get("opentime_today") or business.get("opentime")),
                "tel": string_value(business.get("tel") or merged.get("tel")),
                "website": string_value(business.get("website") or merged.get("website")),
                "district_source": " | ".join(sorted(bundle["regions"])),
                "photos_json": json.dumps(merged.get("photos") or [], ensure_ascii=False),
                "search_hits_json": json.dumps(bundle["search_hits"], ensure_ascii=False),
                "raw_search_json": json.dumps(search_poi, ensure_ascii=False),
                "raw_detail_json": json.dumps(detail_poi, ensure_ascii=False),
            }
        )
    return rows


def merge_poi_data(search_poi: dict[str, Any], detail_poi: dict[str, Any]) -> dict[str, Any]:
    merged = dict(search_poi)
    for key, value in detail_poi.items():
        if value not in (None, "", [], {}):
            merged[key] = value
    return merged


def write_outputs(output_dir: Path, query_log: list[dict[str, Any]], text_hits: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> None:
    (output_dir / "query_log.json").write_text(json.dumps(query_log, ensure_ascii=False, indent=2), encoding="utf-8")

    raw_snapshot = {
        poi_id: {
            "search_poi": bundle["search_poi"],
            "search_hits": bundle["search_hits"],
        }
        for poi_id, bundle in text_hits.items()
    }
    (output_dir / "raw_search_snapshot.json").write_text(
        json.dumps(raw_snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    with (output_dir / "hangzhou_tourism_poi.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    if rows:
        fieldnames = list(rows[0].keys())
        with (output_dir / "hangzhou_tourism_poi.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


def write_summary(
    output_dir: Path,
    city_name: str,
    city_adcode: str,
    regions: list[Region],
    categories: list[dict[str, Any]],
    query_log: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    skip_detail: bool,
    detail_count: int,
) -> None:
    by_region: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for row in rows:
        for region_name in split_pipe_values(row["district_source"]):
            by_region[region_name] = by_region.get(region_name, 0) + 1
        for category_label in split_pipe_values(row["category_label"]):
            by_category[category_label] = by_category.get(category_label, 0) + 1

    summary = {
        "city_name": city_name,
        "city_adcode": city_adcode,
        "regions": [region.__dict__ for region in regions],
        "categories": categories,
        "query_count": len(query_log),
        "poi_count": len(rows),
        "detail_enriched": not skip_detail,
        "detail_count": detail_count,
        "detail_complete": (not skip_detail) and detail_count >= len(rows),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "count_by_region": by_region,
        "count_by_category": by_category,
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def write_sql(sql_path: Path, rows: list[dict[str, Any]]) -> None:
    columns = [
        "poi_id",
        "source",
        "name",
        "category_label",
        "keyword_hits",
        "type",
        "typecode",
        "province_name",
        "city_name",
        "district_name",
        "adcode",
        "address",
        "longitude",
        "latitude",
        "business_area",
        "alias_name",
        "tag_text",
        "rating",
        "cost_text",
        "business_hours",
        "tel",
        "website",
        "district_source",
        "photos_json",
        "search_hits_json",
        "raw_search_json",
        "raw_detail_json",
    ]
    update_columns = [column for column in columns if column != "poi_id"]

    lines = [
        "-- Generated by scripts/data_import/collect_hangzhou_amap_poi.py",
        "USE ai_travel_mvp;",
        "",
    ]

    for row in rows:
        values = ", ".join(sql_literal(row.get(column)) for column in columns)
        updates = ", ".join(f"`{column}` = VALUES(`{column}`)" for column in update_columns)
        lines.append(
            "INSERT INTO `tourism_poi` "
            f"({', '.join(f'`{column}`' for column in columns)}) "
            f"VALUES ({values}) "
            f"ON DUPLICATE KEY UPDATE {updates};"
        )

    sql_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def request_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    query = urlencode({key: value for key, value in params.items() if value not in ("", None, [])})
    last_payload: dict[str, Any] = {}
    for attempt in range(5):
        request = Request(f"{url}?{query}", headers={"User-Agent": "AiTravel-AMap-Collector/1.0"})
        with urlopen(request, timeout=30) as response:
            payload_text = response.read().decode("utf-8")
        payload = json.loads(payload_text)
        last_payload = payload
        if str(payload.get("infocode") or "") not in QPS_LIMIT_INFOCODES:
            return payload
        time.sleep(1.2 * (attempt + 1))
    return last_payload


def ensure_amap_success(payload: dict[str, Any], context: str) -> None:
    status = str(payload.get("status", ""))
    if status in {"1", "true", "True"}:
        return
    info = payload.get("info") or "unknown"
    infocode = payload.get("infocode") or ""
    if str(infocode) in DAILY_LIMIT_INFOCODES:
        raise AMapDailyLimitError(f"AMap request failed for {context}: status={status}, info={info}, infocode={infocode}")
    raise RuntimeError(f"AMap request failed for {context}: status={status}, info={info}, infocode={infocode}")


def parse_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def split_location(value: Any) -> tuple[str, str]:
    if not value or not isinstance(value, str) or "," not in value:
        return "", ""
    longitude, latitude = value.split(",", 1)
    return longitude.strip(), latitude.strip()


def split_pipe_values(value: str) -> list[str]:
    return [item.strip() for item in value.split("|") if item.strip()]


def string_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def sql_literal(value: Any) -> str:
    if value in (None, ""):
        return "NULL"
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


if __name__ == "__main__":
    raise SystemExit(main())
