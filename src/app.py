"""Run from repository root with python -m streamlit run src/app.py."""

import html
from pathlib import Path

import pandas as pd
import streamlit as st

from src.database import DB
from src.prepare import read, redact
from src.query import run, verbalize
from src.schema import TYPES, ZH

st.set_page_config(
    page_title="医患对话图谱 · TuGraph",
    layout="wide",
    initial_sidebar_state="collapsed",
)
st.markdown(
    """<style>
.stApp{background:#f5f8fa;color:#102d41}header[data-testid=stHeader]{background:transparent}
.block-container{max-width:1150px;padding-top:3.2rem;padding-bottom:2rem}
h1,h2,h3{color:#0c3149;letter-spacing:-.02em}h1{font-size:2rem!important}
.eyebrow{color:#00766c;font-size:13px;letter-spacing:2px;font-weight:700}
div[data-testid=stMetric]{padding:14px 19px;border:1px solid #dce5ea;border-radius:12px;background:white}
div[data-testid=stMetricValue]{color:#115776;font-size:1.65rem}
.answer{border-left:4px solid #08796d;padding:14px 18px;background:#e3f3ef;border-radius:6px;line-height:1.8;color:#064139}
.stButton button[kind=primary],.stFormSubmitButton button[kind=primary]{background:#006e65;color:white;border:none}
.stCodeBlock pre{border-radius:10px} div[data-baseweb=tab-list]{gap:1.8rem}
</style>""",
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="eyebrow">TUGRAPH　 /　 中文医疗问答实验</div>', unsafe_allow_html=True
)
st.title("从医患对话到知识图谱")
st.caption(
    "语料检索与教学实验　·　原对话可能含有错误或过时信息，结果不构成诊疗建议。请勿输入个人信息。"
)
tab1, tab2, tab3, tab4 = st.tabs(["图谱问答", "数据与连接", "抽取对比", "查询评测"])


def metrics(items):
    for col, (k, v) in zip(st.columns(len(items)), items):
        col.metric(k, v)


@st.cache_resource(ttl=120)
def connection():
    return DB(True)


def graph_stats():
    return [read(f"results/graph_{m}.json") for m in ("rule", "llm")]


def example_sources(result):
    question = result["question"]
    matched = []
    for h, r, t, ids in read("results/llm_snapshot.json")["edges"]:
        if (h in question and t in result["values"]) or (
            t in question and h in result["values"]
        ):
            matched.append(
                [h, ZH[list(TYPES).index(r)], t, ids.split(",")[0], len(ids.split(","))]
            )
    return matched


with tab1:
    methods = {
        "规则模板": "rule",
        "DeepSeek Flash · 无 Schema": "plain",
        "DeepSeek Flash · 有 Schema": "schema",
    }
    with st.form("ask"):
        qcol, mcol, bcol = st.columns([5, 3, 1], vertical_alignment="bottom")
        question = qcol.text_input("输入中文问题", "高血压有哪些症状？", max_chars=150)
        method = mcol.selectbox("生成方法", list(methods), index=2)
        submit = bcol.form_submit_button("查询", type="primary", width="stretch")
    if submit:
        st.session_state.pop("last", None)
        try:
            q = redact(question)
            if not q or "[隐去]" in q:
                st.warning("请只输入不含身份信息的医学概念。")
            else:
                with st.spinner("正在生成并执行只读查询…"):
                    result = run(connection(), q, methods[method])
                    st.session_state.last = dict(result, question=q, label=method)
        except Exception:
            st.error("请检查 SSH 隧道、只读账号和本地模型配置。")
    if "last" in st.session_state:
        res = st.session_state.last
        st.caption(
            f"本次查询　{res['question']}　·　{res['label']}　·　{res['status']}　·　{res['seconds']:.2f} 秒"
        )
        st.markdown(
            '<div class="answer">' + html.escape(verbalize(res)) + "</div>",
            unsafe_allow_html=True,
        )
        st.markdown("**生成的 Cypher**")
        st.code(res["cypher"] or "未匹配到模板", language="cypher", wrap_lines=True)
        col1, col2 = st.columns([1, 2])
        col1.markdown("**查询结果**")
        col1.dataframe(
            pd.DataFrame({"返回值": res["values"]}),
            hide_index=True,
            width="stretch",
            height=205,
        )
        col2.markdown("**相关证据索引**")
        match = example_sources(res)
        if match:
            col2.dataframe(
                pd.DataFrame(
                    match, columns=["起点", "关系", "终点", "样本编号", "来源数"]
                ),
                hide_index=True,
                width="stretch",
                height=205,
            )
        else:
            col2.caption("多跳、计数或无匹配结果可查看冻结快照中的边及来源编号。")
    else:
        st.info(
            "可尝试「癫痫涉及哪些检查？」或「除了高血压，哪些疾病和它有共同症状？」"
        )
with tab2:
    sample = read("results/sample.json")
    metrics(
        [
            ("原始问答", f"{sample['raw']:,}"),
            ("问答对去重后", f"{sample['unique_pairs']:,}"),
            ("符合筛选条件", f"{sample['eligible']:,}"),
            ("建图 / 测试 / 开发", "1,000 / 100 / 25"),
        ]
    )
    st.subheader("TuGraph 只读连接验证")
    st.caption("Python · HTTP REST　 /　 仅显示图名和实时计数，不输出连接凭据。")
    st.code(
        "MATCH (n) RETURN count(n)\nMATCH ()-[r]->() RETURN count(r)", language="cypher"
    )
    try:

        def query_counts():
            return [
                [
                    g,
                    connection().query("MATCH (n) RETURN count(n)", g)[0][0],
                    connection().query("MATCH ()-[r]->() RETURN count(r)", g)[0][0],
                    "读取成功",
                ]
                for g in ["hw3_rule", "hw3_llm"]
            ]

        st.dataframe(
            pd.DataFrame(
                query_counts(), columns=["图名称", "节点", "关系", "连接状态"]
            ),
            hide_index=True,
            width="stretch",
        )
    except Exception:
        st.warning("未连接到 TuGraph，请检查 SSH 端口转发和只读凭据。")
    st.markdown("**抽取样例 · 仅显示结构化结果**")
    st.caption("同一患者问题及医生回答分别输入两个抽取器。原文仅在本地留存。")
    records = [read(f"results/{k}_pred.json") for k in ["rule", "llm"]]
    idx = next(i for i, x in enumerate(records[1]) if x["edges"])
    st.dataframe(
        pd.DataFrame(
            [
                [pred[idx]["id"], label, h, r, t]
                for pred, label in zip(records, ["规则", "DeepSeek Flash"])
                for h, r, t in pred[idx]["edges"][:3]
            ],
            columns=["编号", "方法", "疾病", "关系", "目标"],
        ),
        hide_index=True,
        width="stretch",
    )
with tab3:
    g1, g2 = graph_stats()
    st.subheader("同一批 1,000 条问答的构建结果")
    metrics(
        [
            ("规则 · 节点", g1["nodes"]),
            ("规则 · 关系", g1["edges"]),
            ("大模型 · 节点", g2["nodes"]),
            ("大模型 · 关系", g2["edges"]),
        ]
    )
    st.dataframe(
        pd.DataFrame(
            [
                [name, *[g["relations"][r] for r in TYPES], f"{g['isolated_rate']:.1%}"]
                for name, g in zip(["规则", "DeepSeek Flash"], [g1, g2])
            ],
            columns=["方法", *ZH, "孤立节点率"],
        ),
        hide_index=True,
        width="stretch",
    )
    st.subheader("抽取质量 · 100 条对话")
    scores = read("results/extraction.json")
    st.dataframe(
        pd.DataFrame(
            [
                [
                    label,
                    k,
                    *[f"{scores[m][s][v]:.2%}" for v in ["precision", "recall", "f1"]],
                ]
                for k, s in [("实体", "entities"), ("三元组", "edges")]
                for label, m in [("规则", "rule"), ("DeepSeek Flash", "llm")]
            ],
            columns=["方法", "评测对象", "精确率", "召回率", "微平均 F1"],
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "参考标注由独立 AI 阅读对话后整理，尚未经人工复核。每条问答内去重，严格匹配类型、名称和关系方向。"
    )
with tab4:
    if Path("results/benchmark.json").exists():
        m = read("results/benchmark.json")
        names = {"rule": "规则模板", "plain": "无 Schema", "schema": "有 Schema"}
        st.subheader("Text2Cypher · 200 道题")
        st.dataframe(
            pd.DataFrame(
                [
                    [
                        names[k],
                        *[
                            f"{r[v]:.2%}"
                            for v in ["execution", "accuracy", "f1", "schema_error"]
                        ],
                        f"{r['seconds']:.2f} s",
                    ]
                    for k, r in m.items()
                ],
                columns=[
                    "方法",
                    "执行率",
                    "结果准确率",
                    "集合 F1",
                    "模式错误率",
                    "平均延迟",
                ],
            ),
            hide_index=True,
            width="stretch",
        )
        st.markdown("**各题型结果准确率**")
        st.dataframe(
            pd.DataFrame(
                [
                    [kind, *[f"{r['by_kind'][kind]:.1%}" for r in m.values()]]
                    for kind in next(iter(m.values()))["by_kind"]
                ],
                columns=["题型", *[names[k] for k in m]],
            ),
            hide_index=True,
            width="stretch",
            height=390,
        )
        st.caption(
            "三组使用同一张冻结图，比较查询返回值。生成失败、拦截或执行错误均计为错误。"
        )
    else:
        st.caption("尚未执行查询评测。")
