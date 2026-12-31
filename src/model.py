"""Content-addressed local cache. One campaign per working directory at a time."""

import concurrent.futures
import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(".env")
ROOT = Path("private")
ROOT.mkdir(exist_ok=True)
LOCK = threading.Lock()
DB = ROOT / "calls.sqlite"
MODEL = os.getenv("LLM_MODEL", "deepseek-flash")
URL = os.getenv("LLM_BASE", "https://api.deepseek.com").rstrip("/")
LIMIT = float(os.getenv("MAX_CNY", "20"))
INPUT = float(os.getenv("CNY_PER_M_INPUT", "2"))
OUTPUT = float(os.getenv("CNY_PER_M_OUTPUT", "8"))
with sqlite3.connect(DB) as db:
    db.execute(
        "CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, key TEXT, task TEXT, cost REAL, prompt INT, completion INT, seconds REAL, answer TEXT, status TEXT)"
    )


def stats():
    with sqlite3.connect(DB) as db:
        return db.execute(
            "SELECT task,count(*),sum(prompt),sum(completion),round(sum(cost),5),sum(status='ok') FROM calls GROUP BY task"
        ).fetchall()


def call(task, system, user, cap=512):
    """Charge the worst case before each attempt, including failed attempts."""
    key = hashlib.sha256(
        json.dumps([MODEL, URL, system, user, cap], ensure_ascii=False).encode()
    ).hexdigest()
    reserve = ((len((system + user).encode()) + 512) * INPUT + cap * OUTPUT) / 1e6
    for attempt in range(3):
        with LOCK, sqlite3.connect(DB) as db:
            row = db.execute(
                "SELECT answer,seconds,cost FROM calls WHERE key=? AND status='ok'",
                (key,),
            ).fetchone()
            if row:
                return json.loads(row[0]), row[1], row[2]
            if (
                db.execute("SELECT COALESCE(sum(cost),0) FROM calls").fetchone()[0]
                + reserve
                > LIMIT
            ):
                raise RuntimeError("预算不足，请检查 private/calls.sqlite")
            rid = db.execute(
                "INSERT INTO calls(key,task,cost,status) VALUES (?,?,?,?)",
                (key, task, reserve, "reserved"),
            ).lastrowid
        start = time.perf_counter()
        status = "error"
        answer = None
        p = c = 0
        cost = reserve
        try:
            token = os.environ.get("LLM_API_KEY")
            if not token and URL == "https://api.deepseek.com":
                token = os.getenv("DEEPSEEK_API_KEY")
            if not token or not URL.startswith("https://"):
                raise RuntimeError("请先配置对应模型服务的 HTTPS 地址和专用 API Key")
            payload = dict(
                model=MODEL,
                temperature=0,
                max_tokens=cap,
                response_format={"type": "json_object"},
                messages=[
                    dict(role="system", content=system),
                    dict(role="user", content=user),
                ],
            )
            payload["reasoning_effort"] = "minimal"
            resp = requests.post(
                URL + "/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + token},
                timeout=70,
                allow_redirects=False,
            )
            resp.raise_for_status()
            data = resp.json()
            p = data["usage"]["prompt_tokens"]
            c = data["usage"]["completion_tokens"]
            cost = (p * INPUT + c * OUTPUT) / 1e6
            if data["choices"][0]["finish_reason"] == "length":
                raise ValueError()
            answer = json.loads(data["choices"][0]["message"]["content"])
            if not isinstance(answer, dict):
                raise ValueError()
            status = "ok"
        except (ValueError, KeyError, requests.RequestException) as err:
            status = type(err).__name__ + str(
                getattr(getattr(err, "response", None), "status_code", "")
            )
        seconds = time.perf_counter() - start
        with LOCK, sqlite3.connect(DB) as db:
            db.execute(
                "UPDATE calls SET cost=?,prompt=?,completion=?,seconds=?,answer=?,status=? WHERE id=?",
                (
                    cost,
                    p,
                    c,
                    seconds,
                    json.dumps(answer, ensure_ascii=False),
                    status,
                    rid,
                ),
            )
        if status == "ok":
            return answer, seconds, cost
        time.sleep(2**attempt)
    raise RuntimeError(task + " " + status)


def batch(items, fn, workers=20):
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for i, res in enumerate(pool.map(fn, items), 1):
            if i % 50 == 0:
                print(i, stats(), flush=True)
            yield res
