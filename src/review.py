"""Prepare a local human-review sheet without publishing dialogue text."""

import csv
import json
from pathlib import Path

from src.prepare import read


def main():
    rows = read("data/processed/dialogues.json")["test"]
    refs = read("data/evaluation/extraction.json")
    Path("private").mkdir(exist_ok=True)

    def safe(x):
        return "'" + x if x.lstrip().startswith(("=", "+", "-", "@")) else x

    with open("private/review.csv", "w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(
            [
                "编号",
                "患者问题",
                "医生回答",
                "参考实体",
                "参考关系",
                "复核意见",
                "修订结果",
            ]
        )
        for row, ref in zip(rows, refs, strict=True):
            assert row["id"] == ref["id"]
            out.writerow(
                [
                    row["id"],
                    safe(row["q"]),
                    safe(row["a"]),
                    json.dumps(ref["entities"], ensure_ascii=False),
                    json.dumps(ref["edges"], ensure_ascii=False),
                    "",
                    "",
                ]
            )


if __name__ == "__main__":
    main()
