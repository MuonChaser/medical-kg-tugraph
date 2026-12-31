# 复现指南

在仓库根目录运行。使用 Python 3.12 与 uv。以下三种路径可以按需要选择。若只核查实验结果，第一种即可。

## 1　离线复算，无需数据库或 API Key

```bash
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen python -m src.chart
```

测试会核查三组逐题答案，按样本编号重新计算抽取指标，检查题集和本地图的对应关系。绘图需要系统安装苹方、黑体或 Noto Sans CJK SC 等中文字体。图表不依赖数据库。仓库中的原始结果可以直接通过 GitHub 阅读。

## 2　恢复快照与问答

### 远端或本地部署

远端已经有 TuGraph 4.5.1 时，先确认远端回环端口 17070 映射 REST 7070，17687 映射 Bolt 7687。通过已经验证主机指纹的 SSH 别名连接，保持转发终端运行。将示例中的 `my-wsl` 换成自己的本地别名。

```bash
# 只用 Python REST
scripts/tunnel.sh my-wsl
# 如果还要登录图管理界面，改用下面这条
CONSOLE=1 scripts/tunnel.sh my-wsl
```

或在本地安装并启动 Docker 后运行以下命令，不要同时占用远端转发端口。Compose 采用 amd64 镜像，在 Apple Silicon 上需要 x86_64 仿真。实际实验使用的是远端既有容器，未在本地实测 Compose。首次登录应按安装包指引更换默认口令，数据存入命名卷。

```bash
docker compose up -d
docker compose ps
```

浏览器打开 `http://127.0.0.1:17070`，本版控制台选择 Bolt，地址为 `127.0.0.1:17687`。只使用 Python 无需 Bolt。不要将数据库端口发布到公网。

### 配置与启动

在新终端创建本地配置。已有配置请保留，切勿把密钥写到脚本、命令行参数或报告中。

```bash
umask 077
test -f .env || cp .env.example .env
chmod 600 .env
```

用本地编辑器填写建图账号 `TUGRAPH_USER` 和 `TUGRAPH_PASSWORD`。建图账号需要创建图、模式与只读用户的权限。模型模式再填 `LLM_API_KEY`。运行以下命令。

```bash
uv run --frozen python -m src.setup
uv run --frozen python -m src.restore
scripts/run_app.sh
```

初始化创建 `hw3_rule`、`hw3_llm` 和专用只读账号，随机生成的只读口令仅追加到本地 .env。不要对无关的同名子图运行。恢复操作核对全部节点与边，遇到冲突停止，不清库。问答页面位于 `http://127.0.0.1:8501`。无需模型时选择“规则模板”，例如输入“高血压有哪些症状？”。“数据与连接”展示实时计数，评测页读取已保存的结果文件。

## 3　从医患原文重做实验

在独立副本和空白作业子图上运行。此路径会调用模型并生成新的结果文件，无需先执行快照恢复。使用上节的数据库配置与初始化命令。

```bash
uv run --frozen python -m src.prepare
uv run --frozen python -m src.rules
uv run --frozen python -m src.extract dev
```

检查开发样本 JSON 和预计费用，核实脱敏满足使用要求后再批量调用。当前使用 15token 的 `deepseek-flash`，输出采用 JSON 对象。模型平台可替换，需兼容 Chat Completions、JSON 输出和当前参数。只发脱敏后的问答及通用提示，不发原始文件、整张图、数据库口令或其他模型的密钥。正则脱敏可能遗漏个人信息，也可能误删医学文本，请勿用于未获授权的真实病历。

```bash
uv run --frozen python -m src.extract test
uv run --frozen python -m src.extract build
uv run --frozen python -m src.score
uv run --frozen python -m src.graph rule
uv run --frozen python -m src.graph llm
uv run --frozen python -m src.questions
uv run --frozen python -m src.benchmark
uv run --frozen python -m src.chart
uv run --frozen pytest -q
```

- `src.prepare` 自动下载固定 CSV，核对哈希，生成本地分组。仓库中的 `data/evaluation/split.json` 记录本次样本编号。编号是数据行从 1 开始的序号，不含表头。
- 建图和查询是两个独立阶段。使用既有图时可直接运行查询评测，使用已有结果时不需要重新调用 API。重新抽取可能生成不同快照，必须配套重新出题和验证，不能将旧题目的期望值套在新图上。
- `src.questions` 先生成本地答案，再通过 Python REST 验证。按题型分配 30 道疾病症状、25 道症状反查、25 道用药、20 道检查、15 道科室、25 道疾病关系、25 道多条件、20 道多跳、10 道聚合和 5 道空结果题。
- 查询按单列集合比较，完全一致记 1 分。集合 F1 为交集大小的两倍除以两集合大小之和，成功且双方皆空记 1 分。查询未执行或失败记 0 分。Schema 校验允许省略关系名称的合法连边写法，中文标签与属性也参与模式检查。模型输出以只读账号执行，设 15 秒查询超时与 1,000 行上限。
- 模型输出保存在忽略目录 `private/calls.sqlite`，缓存键包含服务地址、模型名、提示、输入和输出上限。重跑复用成功的模型响应，重新执行数据库查询。单工作目录一次只运行一个批处理，断网后恢复隧道并重跑相应步骤。未完成的请求按预留费用计，避免低估预算。

## 参考标注

抽取参考标注由 AI 对照原文或长文本节选整理，未用被测模型的输出生成答案，未经临床专家审定。按样本编号，对两个抽取器采用同一套标准。术语保留具体疾病、症状、药名、检查指标和科室。优先依据医生回复判断关系，可以用提问中已明确的疾病补充省略主语。只有猜测、否定、禁忌或纯共现时，不把它们转成肯定关系。并发症有方向，共病无方向。

[可读 JSON](../data/evaluation/extraction.json) 保存类型、实体和三元组。[速记源](../data/evaluation/reference.txt) 与测试样本顺序一致，竖线前是疾病集合，首个疾病作为各关系主语，单独的减号表示没有确认的疾病。下列符号标记尾实体。

| 语义 | 同时标关系 | 只标实体 |
|---|---|---|
| 症状 | `!` | `:` |
| 药物 | `*` | `~` |
| 检查 | `+` | `?` |
| 科室 | `@` | `#` |
| 并发症、共病 | `>`、`=` | 竖线前追加疾病名称 |

速记格式只支持一个主语，多疾病问答可能漏标次要主语的关系。人工复核可在本地运行 `uv run python -m src.review`，从 `private/review.csv` 逐条核对原文、参考实体及关系。文件只供本地复核。

## 费用、耗时和边界

本次正式抽取和问答统一通过 15token 调用 DeepSeek Flash。切换服务前的直连试跑单独保留在本机，不参与正式指标。首次试跑发现请求可能将推理计入输出额度，调整后抽取上限为 4,096 tokens，问答为 3,072 tokens，温度为 0，最多请求 3 次。

| 正式环节 | 成功样本 | 模型费用估算 | 每条平均耗时 |
|---|---:|---:|---:|
| 规则建图抽取 | 1,000 | 0 元 | 0.07 毫秒 |
| 模型建图抽取 | 1,000 | 8.03 元 | 10.35 秒 |
| 模型抽取测试 | 100 | 0.79 元 | 9.86 秒 |
| 无 Schema 生成及查询 | 200 | 0.99 元 | 7.18 秒 |
| 有 Schema 生成及查询 | 200 | 0.33 元 | 4.10 秒 |

费用按实验配置每百万输入 1.6 元、输出 6 元估算，合计约 10.14 元，未包括调试、失败重试和交互演示。实际扣款以服务商账单为准。模型阶段有并发，逐条耗时不能直接相加当作总墙钟时间。配置中的 `MAX_CNY` 为本地估算预算，不能替代平台账户限额。可按服务商费率调整输入输出单价。首次直连试跑的保守估算另计约 1.82 元，含中断时预留的额度。模型返回与实时服务负载具有波动性，以仓库快照和逐题结果为本报告取值依据。
