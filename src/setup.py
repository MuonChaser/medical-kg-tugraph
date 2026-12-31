import os
import secrets
import string
from pathlib import Path

from src.database import DB, quote
from src.schema import LABELS, TYPES

GRAPHS = ["hw3_rule", "hw3_llm"]


def setup():
    db = DB()
    gs = {x[0] for x in db.query("CALL dbms.graph.listGraphs()")}
    for g in GRAPHS:
        if g not in gs:
            db.query(f"CALL dbms.graph.createGraph('{g}', 'HW3 Medical dialogue', 2)")
        vs = {x[0] for x in db.query("CALL db.vertexLabels()", g)}
        es = {x[0] for x in db.query("CALL db.edgeLabels()", g)}
        for l in LABELS:
            if l not in vs:
                db.query(
                    f"CALL db.createVertexLabel('{l}','name','name','STRING',false)", g
                )
        for r, t in TYPES.items():
            if r not in es:
                db.query(
                    f"""CALL db.createEdgeLabel('{r}','[["Disease","{t}"]]','sources','STRING',false)""",
                    g,
                )
        print(
            g,
            db.query("CALL db.vertexLabels()", g),
            db.query("CALL db.edgeLabels()", g),
        )
    user = os.getenv("READER_USER", "hw3_reader")
    users = {r[0] for r in db.query("CALL dbms.security.listUsers()")}
    if user not in users:
        pw = "A7" + "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(26)
        )
        db.query(f"CALL dbms.security.createUser({quote(user)},{quote(pw)})")
        with Path(".env").open("a") as f:
            f.write(f"\nREADER_USER={user}\nREADER_PASSWORD={pw}\n")
        os.chmod(".env", 0o600)
    elif not os.getenv("READER_PASSWORD"):
        raise RuntimeError("已有同名用户，请改用新账号名")
    db.query(
        f"CALL dbms.security.modRoleAccessLevel({quote(user)}, {{hw3_llm:'READ',hw3_rule:'READ'}})"
    )


if __name__ == "__main__":
    setup()
