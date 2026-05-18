"""Generate knowledge graph from tourism_poi data directly into Neo4j."""
import os
import pymysql
from neo4j import GraphDatabase

NEO4J_URI = "neo4j://127.0.0.1:7687"
NEO4J_AUTH = (os.getenv("NEO4J_USERNAME", ""), os.getenv("NEO4J_PASSWORD", ""))

MYSQL_CONFIG = {
    "host": "localhost", "port": 3306, "user": os.getenv("MYSQL_USERNAME", ""),
    "password": os.getenv("MYSQL_PASSWORD", ""), "database": "ai_travel_mvp", "charset": "utf8mb4",
}

CATEGORY_TYPE_MAP = {
    "景点与风景": "景点", "文化场馆": "文化场馆",
    "休闲体验": "休闲", "餐饮服务": "美食", "住宿服务": "酒店",
}


def main():
    conn = pymysql.connect(**MYSQL_CONFIG)
    with conn.cursor(pymysql.cursors.DictCursor) as c:
        c.execute("SELECT poi_id, name, category_label, district_name, address, rating, tag_text FROM tourism_poi WHERE name IS NOT NULL")
        pois = c.fetchall()
    conn.close()
    print(f"Loaded {len(pois)} POIs")

    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)

    # Generate nodes
    with driver.session() as s:
        # POI nodes
        for p in pois:
            cat = str(p.get("category_label") or "").split("|")[0].strip()
            node_type = CATEGORY_TYPE_MAP.get(cat, "实体")
            s.run(
                "MERGE (n:Entity {id: $id}) SET n.name = $name, n.type = $type, n.address = $addr, n.rating = $rating",
                id=str(p["poi_id"]), name=p["name"], type=node_type,
                addr=p.get("address") or "", rating=str(p.get("rating") or ""),
            )
        print("Nodes created")

    # Generate relations
    with driver.session() as s:
        # POI → District
        districts = set()
        for p in pois:
            dname = p.get("district_name")
            if dname and dname.strip():
                districts.add(dname.strip())
                s.run(
                    "MERGE (d:District {name: $dname}) "
                    "WITH d "
                    "MATCH (n:Entity {id: $id}) "
                    "MERGE (n)-[:位于]->(d)",
                    dname=dname.strip(), id=str(p["poi_id"]),
                )
        print(f"Districts: {len(districts)}")

        # POI → Category
        for p in pois:
            cat = str(p.get("category_label") or "").split("|")[0].strip()
            ctype = CATEGORY_TYPE_MAP.get(cat, "其他")
            if cat:
                s.run(
                    "MERGE (c:Category {name: $cname, type: $ctype}) "
                    "WITH c "
                    "MATCH (n:Entity {id: $id}) "
                    "MERGE (n)-[:属于]->(c)",
                    cname=cat, ctype=ctype, id=str(p["poi_id"]),
                )
        print("Categories created")

        # Add helper relations: POIs near same district are related
        for dname in districts:
            s.run(
                "MATCH (a:Entity)-[:位于]->(d:District {name: $d}) "
                "WITH collect(a) AS nodes "
                "UNWIND range(0, size(nodes)-2) AS i "
                "WITH nodes[i] AS a, nodes[i+1] AS b "
                "WHERE a.id < b.id "
                "MERGE (a)-[:邻近]->(b)",
                d=dname,
            )
        print("Neighbour relations created")

        # Count
        r = s.run("MATCH (n) RETURN count(n) AS c").single()
        r2 = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()
        print(f"Total: {r['c']} nodes, {r2['c']} relations")

    driver.close()
    print("Done!")


if __name__ == "__main__":
    main()
