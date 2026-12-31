"""Generate from a frozen local edge list. The oracle never uses the tested parsers."""

from collections import Counter, defaultdict
from itertools import combinations
from random import Random

from src.database import DB, quote
from src.prepare import read, save
from src.schema import TYPES

S, D, E, P, C, B = TYPES
FORMS = [
    [
        "{x}有哪些症状？",
        "患有{x}时有哪些表现？",
        "图中{x}会出现哪些不适？",
        "请列出{x}的临床表现。",
        "{x}常见的症状有什么？",
    ],
    [
        "哪些疾病有{y}这一症状？",
        "{y}对应哪些病？",
        "出现{y}时，图里关联了哪些疾病？",
        "能反查一下{y}涉及的疾病吗？",
        "哪些病表现为{y}？",
    ],
    [
        "{x}有哪些相关药物？",
        "医生回答里提及了哪些治疗{x}的药？",
        "图中{x}对应什么药？",
        "查询{x}的用药记录。",
        "和{x}相关的药品名称有哪些？",
    ],
    [
        "{x}涉及哪些检查？",
        "医生给{x}列了哪些检查项目？",
        "关于{x}有哪些化验指标？",
        "想了解{x}的相关检查。",
        "{x}需要查什么？",
    ],
    [
        "{x}挂什么科？",
        "图谱里{x}对应哪个科室？",
        "{x}一般去哪一科就诊？",
        "请查询{x}的就诊科室。",
        "出现{x}应该到哪个科看？",
    ],
    [
        "{x}有哪些并发症？",
        "图中{x}可能并发哪些疾病？",
        "{x}的并发疾病有什么？",
        "请列出{x}相关的并发症。",
        "哪些疾病被记录为{x}的并发症？",
    ],
    ["{x}有哪些共病？", "与{x}同时患有的疾病有哪些？", "图谱中哪些病和{x}共存？"],
    [
        "同时有{y}和{z}两种症状的疾病有哪些？",
        "哪些疾病同时表现为{y}、{z}？",
        "图中既有{y}又有{z}的病有哪些？",
        "请查出症状包含{y}以及{z}的所有疾病。",
    ],
    [
        "除了{x}，哪些疾病和它有共同症状？",
        "与{x}共享至少一种症状的其他疾病有哪些？",
        "查找和{x}有相同症状的其他病。",
        "哪些病与{x}的症状有交集？排除{x}自身。",
    ],
    [
        "{x}有多少种不同症状？",
        "图谱收录了{x}的几种症状？",
        "统计{x}关联的症状数量，去重。",
    ],
]


def make(snap, verify=True):
    rng = Random(318)
    lookup = defaultdict(lambda: defaultdict(set))
    rev = defaultdict(set)
    for h, r, t, _ in snap["edges"]:
        lookup[r][h].add(t)
        if r == S:
            rev[t].add(h)
        if r == B:
            lookup[r][t].add(h)
    out = []

    def add(kind, idx, n, items, build):
        items = sorted(items)
        rng.shuffle(items)
        if len(items) * len(FORMS[idx]) < n:
            raise ValueError((kind, len(items), n))
        for i in range(n):
            args = items[i % len(items)]
            vals, cy, ans = build(args)
            q = FORMS[idx][(i % len(items) + i // len(items)) % len(FORMS[idx])].format(
                **vals
            )
            out.append(
                dict(
                    id="Q%03d" % (len(out) + 1),
                    kind=kind,
                    question=q,
                    cypher=cy,
                    expected=sorted(ans),
                )
            )

    def one(x, r):
        arrow = "-" if r == B else "->"
        cy = f"MATCH (a:Disease {{name:{quote(x)}}})-[:{r}]{arrow}(b:{TYPES[r]}) RETURN DISTINCT b.name"
        return {"x": x}, cy, lookup[r].get(x, set())

    add("疾病症状", 0, 30, lookup[S], lambda x: one(x, S))
    add(
        "症状反查",
        1,
        25,
        rev,
        lambda y: (
            {"y": y},
            f"MATCH (a:Disease)-[:HAS_SYMPTOM]->(b:Symptom {{name:{quote(y)}}}) RETURN DISTINCT a.name",
            rev[y],
        ),
    )
    nb = min(8, len(lookup[B]))
    for k, idx, n, r in [
        ("用药", 2, 25, D),
        ("检查", 3, 20, E),
        ("科室", 4, 15, P),
        ("疾病关系", 5, 25 - nb, C),
        ("疾病关系", 6, nb, B),
    ]:
        add(k, idx, n, lookup[r], lambda x: one(x, r))
    pairs = {p for xs in lookup[S].values() for p in combinations(sorted(xs), 2)}

    def two(pair):
        y, z = pair
        cy = f"MATCH (u:Symptom {{name:{quote(y)}}})<-[:HAS_SYMPTOM]-(d:Disease)-[:HAS_SYMPTOM]->(v:Symptom {{name:{quote(z)}}}) RETURN DISTINCT d.name"
        return dict(y=y, z=z), cy, rev[y] & rev[z]

    add("多条件", 7, 25, pairs, two)

    def shared(x):
        cy = f"MATCH (a:Disease {{name:{quote(x)}}})-[:HAS_SYMPTOM]->(s:Symptom)<-[:HAS_SYMPTOM]-(b:Disease) WHERE b.name <> a.name RETURN DISTINCT b.name"
        return dict(x=x), cy, set.union(*(rev[v] for v in lookup[S][x])) - {x}

    add("多跳", 8, 20, [x for x in lookup[S] if shared(x)[2]], shared)
    add(
        "聚合",
        9,
        10,
        lookup[S],
        lambda x: (
            dict(x=x),
            one(x, S)[1].replace("DISTINCT b.name", "count(DISTINCT b.name)"),
            [len(lookup[S][x])],
        ),
    )
    add(
        "无结果",
        0,
        5,
        [v for l, v in snap["nodes"] if l == "Disease" and v not in lookup[S]],
        lambda x: one(x, S),
    )
    assert len(out) == len(set(r["question"] for r in out)) == 200
    assert sum(not r["expected"] for r in out) == 5
    if verify:
        from concurrent.futures import ThreadPoolExecutor

        db = DB(True)

        def check(row):
            got = sorted(set(v[0] for v in db.query(row["cypher"], "hw3_llm")))
            if got != row["expected"]:
                raise ValueError((row["id"], got, row["expected"]))

        with ThreadPoolExecutor(5) as pool:
            list(pool.map(check, out))
    return out


if __name__ == "__main__":
    out = make(read("results/llm_snapshot.json"))
    save("data/evaluation/questions.json", out)
    print("200 条参考查询与快照一致", Counter(x["kind"] for x in out))
