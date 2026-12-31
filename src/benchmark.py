from collections import Counter
from statistics import mean

from src.database import DB
from src.model import batch, stats
from src.prepare import read, save
from src.query import run


def score(row, res):
    a, b = set(row["expected"]), set(res["values"])
    ok = res["status"] == "ok"
    f = 2 * len(a & b) / (len(a) + len(b)) if a or b else 1
    return dict(
        id=row["id"], kind=row["kind"], correct=ok and a == b, f1=f if ok else 0, **res
    )


def summary(rows):
    return dict(
        n=len(rows),
        execution=mean(x["status"] == "ok" for x in rows),
        accuracy=mean(x["correct"] for x in rows),
        f1=mean(x["f1"] for x in rows),
        schema_error=mean(x["status"] == "schema" for x in rows),
        seconds=mean(x["seconds"] for x in rows),
        cost=sum(x["cost"] for x in rows),
        statuses=dict(Counter(x["status"] for x in rows)),
        by_kind={
            k: mean(x["correct"] for x in rows if x["kind"] == k)
            for k in dict.fromkeys(x["kind"] for x in rows)
        },
    )


def main():
    db = DB(True)
    rows = read("data/evaluation/questions.json")
    out = {}
    for method in ["rule", "schema", "plain"]:

        def evaluate(row):
            return score(row, run(db, row["question"], method))

        results = list(batch(rows, evaluate, workers=6 if method == "rule" else 20))
        save("results/query_" + method + ".json", results)
        out[method] = summary(results)
        save("results/benchmark.json", out)
        print(method, out[method], flush=True)
    print(stats())


if __name__ == "__main__":
    main()
