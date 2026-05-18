"""Add historical figures and relations to Neo4j knowledge graph."""
import os
from neo4j import GraphDatabase

driver = GraphDatabase.driver("neo4j://127.0.0.1:7687", auth=(os.getenv("NEO4J_USERNAME", ""), os.getenv("NEO4J_PASSWORD", "")))

with driver.session() as s:
    # Add figures
    figures = [
        ("苏东坡", "人物", "北宋文学家，曾任杭州知州"),
        ("白居易", "人物", "唐代诗人，曾任杭州刺史"),
        ("岳飞", "人物", "南宋抗金名将"),
        ("慧理", "人物", "东晋僧人，灵隐寺开山祖师"),
        ("苏轼", "人物", "即苏东坡"),
    ]
    for name, ntype, desc in figures:
        s.run("MERGE (n:Entity {id: $id}) SET n.name=$n, n.type=$t, n.description=$d",
              id=name, n=name, t=ntype, d=desc)

    # Add dynasties
    for d in ["北宋", "南宋", "唐代", "东晋", "清代"]:
        s.run("MERGE (n:Entity {id: $id}) SET n.name=$n, n.type='朝代'", id=d, n=d)

    # Add events
    events = [
        ("疏浚西湖", "事件"), ("修筑苏堤", "事件"),
        ("开山建寺", "事件"), ("修筑白堤", "事件"),
    ]
    for name, ntype in events:
        s.run("MERGE (n:Entity {id: $id}) SET n.name=$n, n.type=$t", id=name, n=name, t=ntype)

    print("Added figures, dynasties, events")

    # Relations
    rels = [
        ("苏东坡", "疏浚", "疏浚西湖"),
        ("苏东坡", "修建", "修筑苏堤"),
        ("苏轼", "同人", "苏东坡"),
        ("苏东坡", "任职于", "北宋"),
        ("白居易", "修建", "修筑白堤"),
        ("白居易", "任职于", "唐代"),
        ("岳飞", "生活于", "南宋"),
        ("慧理", "创建", "开山建寺"),
    ]
    for src, rel, tgt in rels:
        s.run("MATCH (a:Entity {id: $s}) MATCH (b:Entity {id: $t}) MERGE (a)-[r:" + rel + "]->(b)", s=src, t=tgt)
    print("Added figure relations")

    # Link to POIs
    links = [
        ("苏东坡", "苏堤"), ("苏东坡", "西湖"),
        ("白居易", "白堤"), ("岳飞", "岳王"),
        ("慧理", "灵隐寺"), ("慧理", "西湖"),
        ("白居易", "西湖"),
    ]
    for fig, poi in links:
        s.run("MATCH (f:Entity {id: $fig}) MATCH (p:Entity) WHERE p.name CONTAINS $poi AND p.type IN ['景点','文化场馆','休闲'] MERGE (f)-[:关联]->(p)",
              fig=fig, poi=poi)
    print("Added POI links")

    # Count
    r = s.run("MATCH (n) RETURN count(n) AS c").single()
    r2 = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()
    print(f"Final: {r['c']} nodes, {r2['c']} relations")

driver.close()
print("Done!")
