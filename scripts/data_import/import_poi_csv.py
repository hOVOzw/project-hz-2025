"""Import tourism POI CSV into MySQL."""
import csv
import os
import sys
import pymysql

CSV_PATH = "E:/Desktop/PaperImage/代码/data/temp/amap/hangzhou_poi/hangzhou_tourism_poi.csv"

conn = pymysql.connect(
    host="localhost", port=3306, user=os.getenv("MYSQL_USERNAME", ""), password=os.getenv("MYSQL_PASSWORD", ""),
    database="ai_travel_mvp", charset="utf8mb4",
)

with open(CSV_PATH, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

print(f"CSV rows: {len(rows)}")

addr = sum(1 for r in rows if r.get("address", "").strip())
photos = sum(1 for r in rows if r.get("photos_json", "").strip() not in ("", "[]", "null"))
tags = sum(1 for r in rows if r.get("tag_text", "").strip())
print(f"has address: {addr}")
print(f"has photos: {photos}")
print(f"has tags: {tags}")

cols = [
    "poi_id", "source", "name", "category_label", "keyword_hits",
    "type", "typecode", "province_name", "city_name", "district_name",
    "adcode", "address", "longitude", "latitude", "business_area",
    "alias_name", "tag_text", "rating", "cost_text", "business_hours",
    "tel", "website", "district_source", "photos_json", "search_hits_json",
    "raw_search_json", "raw_detail_json",
]

with conn.cursor() as c:
    c.execute("DELETE FROM tourism_poi")
conn.commit()
print("Cleared old POIs")

with conn.cursor() as c:
    count = 0
    for row in rows:
        vals = tuple(row.get(col, "") for col in cols)
        c.execute(
            f"INSERT INTO tourism_poi ({','.join(cols)}) "
            f"VALUES ({','.join(['%s'] * len(cols))})",
            vals,
        )
        count += 1
conn.commit()
print(f"Inserted {count} POIs")

with conn.cursor() as c:
    c.execute("SELECT COUNT(*) FROM tourism_poi")
    print(f"DB total: {c.fetchone()[0]}")
conn.close()
