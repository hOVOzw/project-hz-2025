from __future__ import annotations

import argparse
import math
import os
import sys
import time
import json
import urllib.request
import urllib.error
from typing import Any

import pymysql

API_KEY = os.getenv("AMAP_API_KEY", "")

MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": os.getenv("MYSQL_USERNAME", ""),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": "ai_travel_mvp",
    "charset": "utf8mb4",
}

AMAP_WALKING_URL = "https://restapi.amap.com/v3/direction/walking"

AREA_CENTERS = {
    "西湖": (120.1398, 30.2489),
    "运河": (120.1714, 30.3227),
    "西溪": (120.0640, 30.2706),
    "钱塘江滨": (120.2128, 30.2367),
    "湘湖": (120.2313, 30.1494),
    "龙井虎跑": (120.1192, 30.2175),
    "萧山": (120.2644, 30.1822),
    "余杭": (120.2964, 30.4167),
    "临平": (120.3024, 30.4227),
    "下沙": (120.3479, 30.3102),
}
AREA_RADIUS_KM = 8.0
OTHER_AREA = "其他"

CATEGORY_THEME_MAP = {
    "scenic": "经典观光",
    "culture": "文化探访",
    "leisure": "休闲漫步",
    "food": None,
    "lodging": None,
}

CATEGORY_LABEL_TO_ID = {
    "景点与风景": "scenic",
    "文化场馆": "culture",
    "休闲体验": "leisure",
    "餐饮服务": "food",
    "住宿服务": "lodging",
}

# Stay duration in hours per POI category
CATEGORY_STAY_HOURS: dict[str | None, float] = {
    "scenic": 1.5,
    "culture": 1.0,
    "leisure": 1.0,
    "food": 0.5,
    "lodging": 0.0,
    None: 1.0,  # fallback
}

MIN_POIS_PER_ROUTE = 2
MAX_POIS_PER_ROUTE = 8
FOOD_INSERT_GAP_KM = 3.0
MAX_WALK_KM = 5.0       # skip POI pairs with walk > 5 km (not walkable)
START_HOUR = 9.0
END_HOUR = 20.0         # no POI should be scheduled to arrive after this


def haversine_km(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def parse_rating(value: Any) -> float:
    if value is None:
        return 0.0
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return 0.0


def format_time(hours_float: float) -> str:
    total_minutes = int(round(hours_float * 60))
    h = (total_minutes // 60) % 24
    m = total_minutes % 60
    return f"{h:02d}:{m:02d}"


def format_hours(total_minutes: int) -> str:
    """Format minutes as 'Xh Ym' for display."""
    h = total_minutes // 60
    m = total_minutes % 60
    if m == 0:
        return f"{h}h"
    return f"{h}h{m}m"


def stay_hours_for_poi(category_label: str | None) -> float:
    """Return stay duration in hours based on POI category label."""
    if not category_label:
        return CATEGORY_STAY_HOURS[None]
    for label in category_label.split("|"):
        cat_id = CATEGORY_LABEL_TO_ID.get(label.strip())
        if cat_id and cat_id in CATEGORY_STAY_HOURS:
            return CATEGORY_STAY_HOURS[cat_id]
    return CATEGORY_STAY_HOURS[None]


def fetch_walking_duration(
    origin_lng: float, origin_lat: float,
    dest_lng: float, dest_lat: float,
    sleep_seconds: float = 1.0,
) -> tuple[int, int]:
    """Call Amap walking directions API, return (duration_seconds, distance_meters)."""
    params = (
        f"origin={origin_lng},{origin_lat}"
        f"&destination={dest_lng},{dest_lat}"
        f"&key={API_KEY}"
    )
    url = f"{AMAP_WALKING_URL}?{params}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError) as e:
        print(f"    WARNING: walking API failed: {e}", file=sys.stderr)
        return 0, 0

    if str(data.get("status")) != "1" or str(data.get("info")).upper() != "OK":
        print(f"    WARNING: walking API error: {data.get('info')}", file=sys.stderr)
        return 0, 0

    route_obj = data.get("route", {})
    paths = route_obj.get("paths") or []
    if not paths:
        return 0, 0

    path = paths[0]
    duration = int(path.get("duration", 0))
    distance = int(path.get("distance", 0))
    time.sleep(sleep_seconds)
    return duration, distance


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate curated theme routes from tourism_poi data."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Write routes to MySQL (default: dry-run).",
    )
    parser.add_argument(
        "--route-count",
        type=int,
        default=8,
        help="Maximum number of routes to generate (default: 8).",
    )
    parser.add_argument(
        "--no-walking",
        action="store_true",
        help="Skip Amap walking API calls; use haversine / 5kmh fallback.",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=1.0,
        help="Sleep between walking API calls (default: 1.0s).",
    )
    return parser.parse_args()


# Only include POIs from these Hangzhou urban districts (exclude rural counties)
URBAN_DISTRICTS = {
    "西湖区", "上城区", "拱墅区", "滨江区",
    "萧山区", "余杭区", "钱塘区", "临平区",
    "富阳区", "临安区",
}


def read_pois(conn) -> list[dict[str, Any]]:
    sql = """
        SELECT poi_id, name, category_label, longitude, latitude, rating, district_name
        FROM tourism_poi
        WHERE longitude IS NOT NULL
          AND latitude IS NOT NULL
          AND name IS NOT NULL
          AND name != ''
    """
    with conn.cursor(pymysql.cursors.DictCursor) as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def assign_area(lng: float, lat: float) -> str:
    best_area = OTHER_AREA
    best_dist = float("inf")
    for area_name, (clng, clat) in AREA_CENTERS.items():
        dist = haversine_km(lng, lat, clng, clat)
        if dist <= AREA_RADIUS_KM and dist < best_dist:
            best_dist = dist
            best_area = area_name
    return best_area


def theme_ids_from_label(category_label: str | None) -> list[str]:
    if not category_label:
        return []
    ids: list[str] = []
    for label in category_label.split("|"):
        label = label.strip()
        cat_id = CATEGORY_LABEL_TO_ID.get(label)
        if cat_id and CATEGORY_THEME_MAP.get(cat_id) is not None:
            ids.append(cat_id)
    return ids


def category_label_contains_food(category_label: str | None) -> bool:
    if not category_label:
        return False
    return any(
        CATEGORY_LABEL_TO_ID.get(label.strip()) == "food"
        for label in category_label.split("|")
        if label.strip()
    )


def greedy_nearest_neighbor(
    pois: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if len(pois) <= 1:
        return list(pois)

    remaining = list(pois)
    ordered = [remaining.pop(0)]

    while remaining:
        last_lng = float(ordered[-1]["longitude"])
        last_lat = float(ordered[-1]["latitude"])
        best_idx = 0
        best_dist = float("inf")
        for i, poi in enumerate(remaining):
            dist = haversine_km(
                last_lng,
                last_lat,
                float(poi["longitude"]),
                float(poi["latitude"]),
            )
            if dist < best_dist:
                best_dist = dist
                best_idx = i
        ordered.append(remaining.pop(best_idx))

    return ordered


def build_route(
    area: str,
    theme: str,
    theme_pois: list[dict[str, Any]],
    food_pool: list[dict[str, Any]],
    use_walking_api: bool,
    sleep_seconds: float,
) -> dict[str, Any] | None:
    if len(theme_pois) < MIN_POIS_PER_ROUTE:
        return None

    candidates = sorted(theme_pois, key=lambda p: parse_rating(p.get("rating")), reverse=True)
    selected = candidates[: min(MAX_POIS_PER_ROUTE, len(candidates))]
    if len(selected) < MIN_POIS_PER_ROUTE:
        return None

    ordered = greedy_nearest_neighbor(selected)
    route_poi_ids = {p["poi_id"] for p in ordered}

    route_sequence: list[dict[str, Any]] = []
    for i, poi in enumerate(ordered):
        route_sequence.append({"type": "theme", "poi": poi})

        if i >= len(ordered) - 1:
            break

        gap_km = haversine_km(
            float(poi["longitude"]),
            float(poi["latitude"]),
            float(ordered[i + 1]["longitude"]),
            float(ordered[i + 1]["latitude"]),
        )

        if gap_km > FOOD_INSERT_GAP_KM:
            mid_lng = (float(poi["longitude"]) + float(ordered[i + 1]["longitude"])) / 2
            mid_lat = (float(poi["latitude"]) + float(ordered[i + 1]["latitude"])) / 2

            best_food: dict[str, Any] | None = None
            best_food_dist = float("inf")
            for food in food_pool:
                if food["poi_id"] in route_poi_ids:
                    continue
                fd = haversine_km(
                    mid_lng, mid_lat,
                    float(food["longitude"]),
                    float(food["latitude"]),
                )
                if fd < best_food_dist:
                    best_food_dist = fd
                    best_food = food

            if best_food is not None:
                route_sequence.append({"type": "food", "poi": best_food})
                route_poi_ids.add(best_food["poi_id"])

    # ---- Build time schedule with real walking data ---------------------------
    time_list: list[str] = []
    walking_info: list[dict[str, Any]] = []
    hour_counter = START_HOUR
    total_stay_minutes = 0
    total_walk_minutes = 0

    for idx, item in enumerate(route_sequence):
        poi = item["poi"]

        # Truncate if arrival exceeds end-of-day
        if hour_counter >= END_HOUR:
            route_sequence = route_sequence[:idx]
            break

        time_list.append(format_time(hour_counter))

        # Stay duration
        stay_h = stay_hours_for_poi(poi.get("category_label"))
        stay_m = int(stay_h * 60)
        total_stay_minutes += stay_m
        hour_counter += stay_h

        # Walking to the next POI (if not last)
        if idx < len(route_sequence) - 1:
            next_poi = route_sequence[idx + 1]["poi"]
            lng1 = float(poi["longitude"])
            lat1 = float(poi["latitude"])
            lng2 = float(next_poi["longitude"])
            lat2 = float(next_poi["latitude"])

            # Skip if too far to walk
            direct_km = haversine_km(lng1, lat1, lng2, lat2)
            if direct_km > MAX_WALK_KM:
                walking_info.append({
                    "from": poi["name"], "to": next_poi["name"],
                    "duration_min": 0, "distance_m": int(direct_km * 1000),
                    "skipped": True,
                })
                continue

            if use_walking_api:
                walk_sec, walk_meters = fetch_walking_duration(
                    lng1, lat1, lng2, lat2, sleep_seconds,
                )
                walk_min = walk_sec // 60
            else:
                # Fallback: assume 5 km/h walking speed
                dist_km = haversine_km(lng1, lat1, lng2, lat2)
                walk_min = int(dist_km / 5.0 * 60)
                walk_meters = int(dist_km * 1000)

            walking_info.append({
                "from": poi["name"],
                "to": next_poi["name"],
                "duration_min": walk_min,
                "distance_m": walk_meters,
            })
            total_walk_minutes += walk_min
            hour_counter += walk_min / 60.0

            # Truncate if next arrival would be too late
            if hour_counter >= END_HOUR:
                route_sequence = route_sequence[:idx + 1]
                break

    # Duration = (last arrival - start) + last POI stay
    total_stay_minutes = 0
    total_walk_minutes_kept = 0
    for wi in walking_info:
        if any(wi["from"] == route_sequence[j]["poi"]["name"] for j in range(len(route_sequence) - 1)):
            total_walk_minutes_kept += wi["duration_min"]
    total_minutes = total_stay_minutes + total_walk_minutes_kept
    # Recalculate: sum stays of kept POIs (no need to re-loop, use stay_hours_for_poi)
    stay_minutes = 0
    for item in route_sequence:
        stay_minutes += int(stay_hours_for_poi(item["poi"].get("category_label")) * 60)
    total_minutes = stay_minutes + total_walk_minutes_kept
    estimated_hours = min(round(total_minutes / 60, 1), 99.9)
    if estimated_hours == 0:
        estimated_hours = round(len(route_sequence) * 1.5, 1)

    if len(route_sequence) < MIN_POIS_PER_ROUTE:
        return None

    # Title / subtitle
    title = f"{area}·{theme}"
    theme_names = [item["poi"]["name"] for item in route_sequence if item["type"] == "theme"]
    top3 = theme_names[:3]
    subtitle = "、".join(top3) + "等"

    cover_poi = max(selected, key=lambda p: parse_rating(p.get("rating")))

    return {
        "title": title,
        "subtitle": subtitle,
        "cover_poi_id": cover_poi["poi_id"],
        "poi_count": len(route_sequence),
        "estimated_hours": estimated_hours,
        "area_name": area,
        "total_stay_minutes": stay_minutes,
        "total_walk_minutes": total_walk_minutes_kept,
        "walking_info": walking_info,
        "sequence": [
            {
                "poi_id": item["poi"]["poi_id"],
                "name": item["poi"]["name"],
                "sort_type": item["type"],
                "estimated_time": time_list[idx],
            }
            for idx, item in enumerate(route_sequence)
        ],
    }


def main() -> int:
    args = parse_args()

    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        pois = read_pois(conn)
        pois = [p for p in pois if p.get("district_name", "") in URBAN_DISTRICTS]
        print(f"Read {len(pois)} POIs from urban districts only", file=sys.stderr)

        use_walking = not args.no_walking

        for poi in pois:
            poi["area"] = assign_area(
                float(poi["longitude"]), float(poi["latitude"])
            )

        area_theme_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        food_pool: list[dict[str, Any]] = []

        for poi in pois:
            cat_label = poi.get("category_label") or ""

            if category_label_contains_food(cat_label):
                food_pool.append(poi)

            for cat_id in theme_ids_from_label(cat_label):
                theme_name = CATEGORY_THEME_MAP[cat_id]
                key = (poi["area"], theme_name)
                area_theme_groups.setdefault(key, []).append(poi)

        print(f"Food POIs available for in-fill: {len(food_pool)}", file=sys.stderr)
        print(f"Area-Theme groups: {len(area_theme_groups)}", file=sys.stderr)
        if use_walking:
            print("Walking API: enabled (use --no-walking to skip)", file=sys.stderr)
        else:
            print("Walking API: disabled (5 km/h fallback)", file=sys.stderr)

        routes: list[dict[str, Any]] = []
        walking_calls = 0
        for (area, theme), group_pois in sorted(area_theme_groups.items()):
            if area == OTHER_AREA:
                continue
            route = build_route(
                area, theme, group_pois, food_pool,
                use_walking_api=use_walking,
                sleep_seconds=args.sleep_seconds,
            )
            if route is not None:
                routes.append(route)
                walking_calls += len(route["walking_info"])
                # Print walking segment summary
                if route["walking_info"]:
                    for wi in route["walking_info"]:
                        print(
                            f"  Walk: {wi['from']} → {wi['to']}  "
                            f"{wi['distance_m']}m  {wi['duration_min']}min",
                            file=sys.stderr,
                        )

        print(f"Total walking API calls: {walking_calls}", file=sys.stderr)

        routes.sort(key=lambda r: (r["area_name"], r["title"]))

        if args.route_count > 0 and len(routes) > args.route_count:
            print(
                f"Limiting output from {len(routes)} to {args.route_count} routes",
                file=sys.stderr,
            )
            routes = routes[: args.route_count]

        if not args.execute:
            print(f"\n=== DRY RUN: {len(routes)} route(s) ===\n")
            for idx, route in enumerate(routes, start=1):
                print(f"--- Route {idx}: {route['title']} ---")
                print(f"  Subtitle       : {route['subtitle']}")
                print(f"  Cover POI      : {route['cover_poi_id']}")
                print(f"  POI Count      : {route['poi_count']}")
                print(f"  Est. Hours     : {route['estimated_hours']}h")
                print(f"    Stay: {route['total_stay_minutes']}min  Walk: {route['total_walk_minutes']}min")
                print(f"  Area           : {route['area_name']}")
                print(f"  Sequence:")
                for seq in route["sequence"]:
                    print(
                        f"    [{seq['sort_type']:5s}] {seq['estimated_time']}  "
                        f"{seq['poi_id']}  {seq['name']}"
                    )
                if route["walking_info"]:
                    print(f"  Walking segments:")
                    for wi in route["walking_info"]:
                        print(
                            f"    {wi['from']} → {wi['to']}  "
                            f"{wi['distance_m']}m  {wi['duration_min']}min"
                        )
                print()
        else:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM theme_route_poi")
                cursor.execute("DELETE FROM theme_route")
                conn.commit()
            print("Cleared existing theme_route / theme_route_poi rows", file=sys.stderr)

            for sort_order, route in enumerate(routes, start=1):
                with conn.cursor() as cursor:
                    cursor.execute(
                        """INSERT INTO theme_route
                           (title, subtitle, cover_poi_id, poi_count,
                            estimated_hours, area_name, sort_order)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (
                            route["title"],
                            route["subtitle"],
                            route["cover_poi_id"],
                            route["poi_count"],
                            route["estimated_hours"],
                            route["area_name"],
                            sort_order,
                        ),
                    )
                    route_id = cursor.lastrowid
                    conn.commit()

                for seq_order, seq in enumerate(route["sequence"], start=1):
                    with conn.cursor() as cursor:
                        cursor.execute(
                            """INSERT INTO theme_route_poi
                               (route_id, poi_id, sort_order, estimated_time)
                               VALUES (%s, %s, %s, %s)""",
                            (route_id, seq["poi_id"], seq_order, seq["estimated_time"]),
                        )
                        conn.commit()

                print(
                    f"Inserted route id={route_id}  {route['title']}  "
                    f"({route['poi_count']} stops  "
                    f"stay={route['total_stay_minutes']}min  walk={route['total_walk_minutes']}min  "
                    f"total={route['estimated_hours']}h)",
                    file=sys.stderr,
                )

            print(
                f"\nInserted {len(routes)} route(s) into theme_route / theme_route_poi",
                file=sys.stderr,
            )

    finally:
        conn.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
