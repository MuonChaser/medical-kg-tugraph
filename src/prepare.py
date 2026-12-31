import csv
import hashlib
import io
import json
import random
import re
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/Toyhom/Chinese-medical-dialogue-data/26724a4357fcd142f0cab81188cacf1a2dd8a827/"
SHA = "133e5f7e9a3255468375c258381d131b1dc0a4fff6d431cbe743884139b1eb25"


def redact(s):
    s = re.sub(
        r"(?:https?://|www\.)\S+|[\w.+-]+@[\w.-]+|[0-9０-９][\d０-９ .-]{5,}[Xx]?|(?:微信号?|QQ|电话|地址|住址|联系人|姓名|我叫|本人叫|身份证|手机号?)\s*[:：]?[^，。；,!?！？\n]{1,40}",
        "[隐去]",
        s,
        flags=re.I,
    )
    s = re.sub(
        r"[\u4e00-\u9fa5]{1,10}(?:省|市|县|医院|街道|小区|路\d+号)|[\u4e00-\u9fa5]{1,3}(?:先生|女士|教授|主任|大夫|医生)",
        "[隐去]",
        s,
    )
    return re.sub(r"\s+", " ", s).strip()


def save(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read(path):
    return json.loads(Path(path).read_text())


def prepare():
    raw = Path("data/raw/sample.csv")
    raw.parent.mkdir(exist_ok=True, parents=True)
    if not raw.exists():
        raw.write_bytes(
            urllib.request.urlopen(
                BASE + urllib.parse.quote("样例_内科5000-6000.csv"), timeout=60
            ).read()
        )
    b = raw.read_bytes()
    if hashlib.sha256(b).hexdigest() != SHA:
        raise ValueError("数据版本不符")
    rows = list(csv.DictReader(io.StringIO(b.decode("gb18030"))))
    pairs = set()
    seen = set()
    valid = []
    for i, row in enumerate(rows, 1):
        pairs.add((row["ask"], row["answer"]))
        q, a = map(redact, (row["ask"], row["answer"]))
        keys = {re.sub(r"[\W\d]", "", s) for s in (q, a)}
        if seen & keys or min(map(len, keys)) < 10 or len(q) + len(a) > 650:
            continue
        if re.search(
            r"[a-zA-Z0-9_]{7,}|(?:联系|加我|电话|微信|姓名|身份证|我叫|住在|扣扣|QQ|邮编|网址|\d{4}年|[省市区县]人)",
            q + a,
        ):
            continue
        seen.update(keys)
        valid.append(dict(id=f"D{i:05}", q=q, a=a))
    rng = random.Random(20261231)
    rng.shuffle(valid)
    groups = dict(dev=valid[:25], test=valid[25:125], build=valid[125:1125])
    assert len(groups["build"]) == 1000
    save("data/processed/dialogues.json", groups)
    stats = dict(
        raw=len(rows),
        unique_pairs=len(pairs),
        eligible=len(valid),
        **{k: len(v) for k, v in groups.items()},
    )
    save("results/sample.json", stats)
    print(stats)


if __name__ == "__main__":
    prepare()
