"""Verify knowledge graph has entities needed for demo."""
import os
from neo4j import GraphDatabase

driver = GraphDatabase.driver("neo4j://127.0.0.1:7687", auth=(os.getenv("NEO4J_USERNAME", ""), os.getenv("NEO4J_PASSWORD", "")))

with driver.session() as s:
    # Counts
    r = s.run("MATCH (n) RETURN count(n) AS c").single()
    r2 = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()
    print(f"Neo4j: {r['c']} nodes, {r2['c']} relations")

    # Check key entities
    queries = [
        ("West Lake", ["xi hu", "xi hu qu"]),
        ("Su Dongpo", ["su dong po", "su shi"]),
        ("Lingyin Temple", ["ling yin si"]),
        ("Hangzhou", ["hang zhou"]),
    ]
    for label, terms in queries:
        for t in terms:
            r = s.run("MATCH (n:Entity) WHERE n.name CONTAINS $q RETURN n.name, n.type LIMIT 3", q=t)
            rows = list(r)
            if rows:
                print(f"  {label}: found {len(rows)} - {[row['n.name'] for row in rows]}")
                break

    # Check Su Dongpo relations
    r = s.run(
        "MATCH (a:Entity)-[r]->(b) WHERE a.name CONTAINS $q "
        "RETURN a.name, type(r), b.name LIMIT 5", q="su dong po"
    )
    rows = list(r)
    if rows:
        print("\nSu Dongpo relations:")
        for row in rows:
            print(f"  {row[0]} -[{row[1]}]-> {row[2]}")

driver.close()
