import os
import re
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv(".env")


def quote(x):
    if not re.fullmatch(r"[A-Za-z0-9_\u4e00-\u9fffⅠⅡⅢαβγ,.-]+", x):
        raise ValueError("非法属性")
    return "'" + x + "'"


class DB:
    def __init__(self, reader=False):
        self.reader = reader
        self.slots = threading.BoundedSemaphore(3)
        self.url = os.getenv("TUGRAPH_URL", "http://127.0.0.1:17070").rstrip("/")
        if not re.fullmatch(r"http://(?:localhost|127\.0\.0\.1):\d+", self.url):
            raise ValueError("仅连接本机或 SSH 隧道")
        self.local = threading.local()
        prefix = "READER_" if reader else "TUGRAPH_"
        self.creds = {
            "user": os.environ[prefix + "USER"],
            "password": os.environ[prefix + "PASSWORD"],
        }
        self.login()

    def session(self):
        if not hasattr(self.local, "s"):
            self.local.s = requests.Session()
            self.local.s.trust_env = False
        return self.local.s

    def login(self):
        resp = self.session().post(self.url + "/login", json=self.creds, timeout=15)
        resp.raise_for_status()
        self.token = resp.json()["jwt"]

    def query(self, script, graph="default"):
        with self.slots:
            for i in range(5):
                try:
                    return self._execute(script, graph)
                except requests.ConnectionError:
                    if not self.reader or i == 4:
                        raise
                    time.sleep(2**i)

    def _execute(self, script, graph):
        for attempt in range(2):
            resp = self.session().post(
                self.url + "/cypher",
                json={"graph": graph, "script": script, "timeout": 15},
                headers={"Authorization": "Bearer " + self.token},
                timeout=30,
            )
            if attempt == 0 and resp.status_code == 401:
                self.login()
                continue
            if not resp.ok:
                if "User" in script or "Password" in script:
                    raise RuntimeError("用户权限操作失败")
                raise RuntimeError(resp.text[:400])
            return resp.json()["result"]
