"""Render the reported numbers directly from the two benchmark summaries."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from src.prepare import read


def render():
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"] = next(
        (
            f
            for f in (
                "PingFang SC",
                "Heiti TC",
                "Arial Unicode MS",
                "Noto Sans CJK SC",
                "Microsoft YaHei",
                "SimHei",
            )
            if f in fonts
        ),
        "sans-serif",
    )
    e = read("results/extraction.json")
    q = read("results/benchmark.json")
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 4.7), dpi=175)
    fig.subplots_adjust(left=0.11, right=0.94, wspace=0.5, bottom=0.19, top=0.66)
    navy = "#123749"
    slate = "#4b7396"
    teal = "#007a6e"
    amber = "#b56235"
    fig.text(0.022, 0.875, "两阶段实验结果", size=20, color=navy, weight="bold")
    fig.text(
        0.022,
        0.815,
        "100 条测试对话  /  200 道快照查询题                                  数据均为本次运行结果，数值越高越好",
        size=11,
        color="#546b7e",
    )
    for a, title, labels, values, colors in [
        (
            ax,
            "知识抽取 · 微平均 F1",
            ["实体 · 规则", "实体 · 模型", "三元组 · 规则", "三元组 · 模型"],
            [e[m][k]["f1"] for k in ("entities", "edges") for m in ("rule", "llm")],
            [slate, teal, slate, teal],
        ),
        (
            bx,
            "查询结果 · 完全正确率",
            ["规则模板", "无 Schema", "有 Schema"],
            [q[m]["accuracy"] for m in ("rule", "plain", "schema")],
            [slate, amber, teal],
        ),
    ]:
        a.set_title(title, loc="left", fontsize=13, color=navy, pad=13)
        a.barh(labels, values, height=0.46, color=colors)
        a.invert_yaxis()
        a.set_xlim(0, 1.18)
        a.set_xticks([0, 0.25, 0.50, 0.75, 1], ["0", "25%", "50%", "75%", "100%"])
        a.tick_params(axis="both", length=0, pad=7, labelsize=10, colors=navy)
        a.spines[:].set_visible(False)
        a.grid(axis="x", color="#e5edf0")
        a.set_axisbelow(True)
        for j, v in enumerate(values):
            a.text(v + 0.018, j, f"{v:.2%}", va="center", fontsize=10, color=navy)
    fig.text(
        0.022,
        0.035,
        "口径说明    抽取使用 AI 整理的弱参考。查询使用同一张大模型图，按返回值集合评分。",
        size=10,
        color="#546b7e",
    )
    fig.savefig("docs/comparison.png", facecolor="white")


if __name__ == "__main__":
    render()
