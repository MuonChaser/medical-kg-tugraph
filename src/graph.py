import hashlib
import json
import re
import sys
from collections import Counter, defaultdict

from src.database import DB, quote
from src.prepare import read, save
from src.schema import LABELS, TYPES
from src.setup import GRAPHS


def fuse(rows):
    nodes = set()
    facts = defaultdict(set)
    evidence = []
    for row in rows:
        nodes.update(map(tuple, row["entities"]))
        for h, r, t, ev in row["edges"]:
            facts[h, r, t].add(row["id"])
            evidence.append(dict(id=row["id"], triple=[h, r, t], evidence=ev))
    edges = [
        (h, r, t, ",".join(sorted(ids))) for (h, r, t), ids in sorted(facts.items())
    ]
    return sorted(nodes), edges, evidence


def summarize(nodes, edges, ev, rows):
    linked = {("Disease", h) for h, r, t, s in edges} | {
        (TYPES[r], t) for h, r, t, s in edges
    }
    return dict(
        nodes=len(nodes),
        edges=len(edges),
        types=dict(Counter(l for l, n in nodes)),
        relations={r: sum(e[1] == r for e in edges) for r in TYPES},
        mentions=sum(len(x["entities"]) for x in rows),
        edge_mentions=len(ev),
        duplicate_rate=1 - len(edges) / max(len(ev), 1),
        isolated_rate=len(set(nodes) - linked) / max(1, len(nodes)),
        evidence_rate=sum(bool(e["evidence"]) for e in ev) / max(len(ev), 1),
        rejected=sum(x["rejected"] for x in rows),
        seconds=sum(x["seconds"] for x in rows),
        cost=sum(x["cost"] for x in rows),
        sha256=hashlib.sha256(json.dumps([nodes, edges]).encode()).hexdigest(),
    )


def groups(xs, n=55):
    for i in range(0, len(xs), n):
        yield xs[i : i + n]


def remote(db, g):
    nodes = []
    edges = []
    for l in LABELS:
        nodes.extend((l, v[0]) for v in db.query(f"MATCH (n:{l}) RETURN n.name", g))
    for r, t in TYPES.items():
        edges.extend(
            (h, r, v, s)
            for h, v, s in db.query(
                f"MATCH (a:Disease)-[e:{r}]->(b:{t}) RETURN a.name,b.name,e.sources", g
            )
        )
    return sorted(nodes), sorted(edges)


def upload(method, nodes, edges):
    db = DB()
    g = "hw3_" + method
    assert g in GRAPHS
    for l, name in nodes:
        if l not in LABELS:
            raise ValueError("label")
        quote(name)
    for h, r, t, sources in edges:
        if r not in TYPES or not re.fullmatch(r"D[0-9]{5}(,D[0-9]{5})*", sources):
            raise ValueError("edge")
        quote(h)
        quote(t)
    n0, e0 = remote(db, g)
    if set(n0) - set(nodes) or set(e0) - set(edges):
        raise ValueError("图快照已改变，请使用新的作业子图，禁止覆盖")
    ns = set(n0)
    es = set(e0)
    for l in LABELS:
        for part in groups(
            [quote(v) for label, v in nodes if label == l and (l, v) not in ns]
        ):
            db.query(
                f"UNWIND [{','.join(part)}] AS value MERGE (n:{l} {{name:value}})", g
            )
    for r, t in TYPES.items():
        for part in groups(
            [
                dict(src=a, dst=b, sources=s)
                for a, rel, b, s in edges
                if r == rel and (a, r, b, s) not in es
            ]
        ):
            specs = [dict(type="Disease", key="src"), dict(type=t, key="dst"), part]
            args = ",".join(
                "'" + json.dumps(x, ensure_ascii=False) + "'" for x in specs
            )
            counts = db.query(f"CALL db.upsertEdgeByJson('{r}',{args})", g)[0]
            if counts[1] or counts[2]:
                raise RuntimeError(counts)
    live = remote(db, g)
    if live != (nodes, edges):
        raise ValueError((len(live[0]), len(live[1]), len(nodes), len(edges)))


def put(method):
    rows = read("data/processed/build_" + method + ".json")
    nodes, edges, ev = fuse(rows)
    assert len(rows) == 1000
    upload(method, nodes, edges)
    save(f"data/processed/{method}_evidence.json", ev)
    save(f"results/{method}_snapshot.json", dict(nodes=nodes, edges=edges))
    result = summarize(nodes, edges, ev, rows)
    save("results/graph_" + method + ".json", result)
    print(method, result)


if __name__ == "__main__":
    put(sys.argv[1])
