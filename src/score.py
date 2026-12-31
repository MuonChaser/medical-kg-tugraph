from pathlib import Path

from src.prepare import read, save
from src.schema import TYPES, norm, triple


def reference():
    group = read("data/processed/dialogues.json")["test"]
    lines = Path("data/evaluation/reference.txt").read_text().splitlines()
    refs = []
    codes = {
        "!": "Symptom",
        "*": "Drug",
        "+": "Examination",
        "@": "Department",
        ">": "Disease",
        "=": "Disease",
        ":": "Symptom",
        "~": "Drug",
        "?": "Examination",
        "#": "Department",
    }
    for data, line in zip(group, lines, strict=True):
        diseases, *fields = line.split("|")
        h = diseases.split()[0]
        ents = {("Disease", norm(t)) for t in diseases.split() if t != "-"}
        rel = set()
        for f in fields:
            for v in f[1:].split():
                ents.add((codes[f[0]], norm(v)))
                if f[0] in "!*+@>=":
                    r = list(TYPES)["!*+@>=".index(f[0])]
                    assert h != "-"
                    rel.add(triple(h, r, v))
        refs.append(dict(id=data["id"], entities=sorted(ents), edges=sorted(rel)))
    return refs


def prf(g, p):
    hit = len(g & p)
    return dict(
        reference=len(g),
        predicted=len(p),
        tp=hit,
        precision=hit / max(1, len(p)),
        recall=hit / max(1, len(g)),
        f1=2 * hit / max(1, len(g) + len(p)),
    )


def score():
    refs = reference()
    save("data/evaluation/extraction.json", refs)
    out = {}

    def sets(rows, key):
        return {(row["id"], *item[:3]) for row in rows for item in row[key]}

    for method in ["rule", "llm"]:
        preds = read("data/processed/test_" + method + ".json")
        assert [x["id"] for x in refs] == [x["id"] for x in preds]
        result = {k: prf(sets(refs, k), sets(preds, k)) for k in ["entities", "edges"]}
        for r in TYPES:
            result[r] = prf(
                *(
                    {v for v in sets(rows, "edges") if v[2] == r}
                    for rows in [refs, preds]
                )
            )
        result["seconds"] = sum(x["seconds"] for x in preds)
        result["cost"] = sum(x["cost"] for x in preds)
        out[method] = result
        save(
            "results/" + method + "_pred.json",
            [
                dict(
                    id=x["id"],
                    entities=x["entities"],
                    edges=[e[:3] for e in x["edges"]],
                )
                for x in preds
            ],
        )
        print(method, result["entities"], result["edges"])
    save("results/extraction.json", out)


if __name__ == "__main__":
    score()
