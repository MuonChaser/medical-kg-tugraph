from pathlib import Path

import pytest

from src.benchmark import score
from src.extract import clean
from src.graph import fuse
from src.prepare import read, redact
from src.query import Rejected, guard, verbalize
from src.questions import make
from src.rules import rule
from src.schema import triple
from src.score import prf


def test_redaction():
    s = redact("我叫测试者，电话13800000000，test@example.com。头晕")
    assert all(x not in s for x in ["138", "test@", "测试者"]) and "头晕" in s


def test_direction():
    assert triple("高血压病", "COMORBID_WITH", "糖尿病") == triple(
        "糖尿病", "COMORBID_WITH", "高血压"
    )
    assert triple("高血压", "HAS_COMPLICATION", "脑出血") != triple(
        "脑出血", "HAS_COMPLICATION", "高血压"
    )


def test_evidence():
    x = {"id": "D00", "q": "高血压", "a": "高血压的表现有头晕。不能服用阿司匹林。"}
    out = clean(
        x,
        {
            "edges": [
                ["高血压", "HAS_SYMPTOM", "头晕", "表现有头晕"],
                ["高血压", "TREATED_WITH", "阿司匹林", "不能服用阿司匹林"],
                ["高血压", "HAS_SYMPTOM", "发热", "发热"],
            ]
        },
    )
    assert len(out["edges"]) == 1 and out["rejected"] == 2
    assert all(e[2] != "阿司匹林" for e in rule(x)["edges"])
    assert len(fuse([out, out])[1]) == 1


@pytest.mark.parametrize(
    "q",
    [
        "CREATE (n)",
        "MATCH(n) DETACH DELETE n RETURN n",
        "MATCH(n) RETURN n; DROP GRAPH x",
        "MATCH (n) SET n.x=2 RETURN n",
        "MATCH (n) CALL db.labels() RETURN n",
        "MATCH (n) RETURN n // bad",
        "MATCH (n)-[*]->(b) RETURN b",
        "MATCH(n) RETURN n LIMIT 20000",
        "MATCH (n:Unknown) RETURN n.name",
        "MATCH(n:Disease) RETURN n.age",
        "MATCH(n) RETURN n UNION MATCH (m) RETURN m",
        "MATCH(n) RETURN sleep(1)",
    ],
)
def test_reject(q):
    with pytest.raises(Rejected):
        guard(q)


def test_guard():
    q = "MATCH (n:Disease {name:'高血压'})-[:HAS_SYMPTOM]->(s:Symptom) RETURN DISTINCT s.name"
    assert guard(q) == q + " LIMIT 1000"


def test_empty():
    r = {"id": "Q", "expected": [], "kind": "无结果"}
    for status, expected in [("ok", 1), ("unsafe", 0)]:
        v = score(r, dict(status=status, values=[]))
        assert v["f1"] == expected == v["correct"]
    assert "未收录" in verbalize(dict(status="ok", values=[]))
    assert prf({1, 2}, {2, 3})["f1"] == 0.5


def test_references():
    refs = read("data/evaluation/extraction.json")
    assert len({x["id"] for x in refs}) == len(refs) == 100
    for m in ("llm", "rule"):
        preds = read("results/" + m + "_pred.json")
        assert [x["id"] for x in preds] == [x["id"] for x in refs]
        for key in ["entities", "edges"]:
            result = prf(
                *(
                    {(x["id"], *item) for x in xs for item in x[key]}
                    for xs in (refs, preds)
                )
            )
            assert result == read("results/extraction.json")[m][key]


def test_frozen_questions():
    path = Path("results/llm_snapshot.json")
    if not path.exists():
        pytest.skip("等待冻结图谱")
    rows = make(read(path), False)
    assert rows == read("data/evaluation/questions.json")
    for r in rows:
        guard(r["cypher"])
    assert len(rows) == 200 and sum(not r["expected"] for r in rows) == 5
    assert not (
        {v for x in read("data/evaluation/extraction.json") for v in [x["id"]]}
        & {v for e in read(path)["edges"] for v in e[3].split(",")}
    )


def test_untyped_edges_and_unknown_chinese_label():
    guard("MATCH (a:Disease)--(b) RETURN DISTINCT b.name")
    with pytest.raises(Rejected, match="schema"):
        guard("MATCH (a:疾病)--(b) RETURN DISTINCT b.name")
    with pytest.raises(Rejected, match="unsafe"):
        guard("MATCH (a)--(b)--(c)--(d) RETURN d.name")


def test_all_query_metrics():
    from src.benchmark import summary

    questions = read("data/evaluation/questions.json")
    for method, agg in read("results/benchmark.json").items():
        rows = read("results/query_" + method + ".json")
        assert len(rows) == len(questions) == 200
        assert summary(rows) == agg
        for x, q in zip(rows, questions, strict=True):
            assert x["id"] == q["id"]
            assert x["correct"] == (
                x["status"] == "ok" and set(x["values"]) == set(q["expected"])
            )
