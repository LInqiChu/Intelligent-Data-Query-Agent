# DataAgent

参考企业级 DataAgent 架构思想的个人 POC：用 **NL2DSL → DSL2SQL** 做低幻觉数据取数，而不是让大模型直接写 SQL。

面向本地仿真电商数据，实现：

- 指标白名单（MetricStore）
- 自然语言 → 受控 DSL
- 模板编译 SQL + DuckDB 执行
- LangGraph 澄清状态机
- Streamlit 多轮对话与会话历史

> 本项目是个人可落地的轻量实现，**不包含**企业数仓、dbt、DataHub、权限体系与 L3 归因报告（仅预留扩展接口）。

---

## 为什么不用裸 Text2SQL

| 裸 Text2SQL | 本项目 |
|-------------|--------|
| 模型直接生成 SQL | 模型只生成结构化 DSL |
| 口径/字段错误难自修复 | Pydantic + 业务白名单硬拦截 |
| 方言与列名幻觉常见 | SQL 由编译器确定性生成 |
| 结果难解释 | Demo 同时展示回复、SQL、表格 |

---

## 架构

```
用户自然语言
    → 元数据召回（关键词 / 可选向量 RAG）
    → NL2DSL（LLM → QueryDSL JSON）
    → Pydantic 结构校验 + DSLValidator 业务校验
         ├─ 需澄清 → LangGraph clarify → 用户确认 → 再执行
         └─ 可执行 → DSL2SQL 编译 → EXPLAIN → DuckDB → 结果展示
```

核心思想：**语义理解交给大模型，工程确定性交给代码。**

---

## 技术栈

| 层级 | 技术 |
|------|------|
| Agent | LangGraph + MemorySaver |
| LLM | Gemini / OpenAI 兼容接口（可配置） |
| 语义层 | 自建 MetricStore（YAML） |
| 召回 | 关键词同义词（默认）/ Chroma 向量（可选） |
| 引擎 | DuckDB |
| 校验 | Pydantic + DSLValidator |
| Demo | Streamlit |
| 测试 | pytest + 黄金 Case |

---

## 快速开始

### 1. 安装

```bash
git clone <your-repo-url>
cd data-agent
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

编辑 `.env`（**不要**把真实 Key 提交到 GitHub）：

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.6-flash
```

也支持 OpenAI 兼容接口（DeepSeek 等），将 `LLM_PROVIDER` 改为 `openai` 并填写对应变量即可。

### 3. 初始化数据（推荐零 Token）

```bash
python scripts/init_db.py --skip-rag
```

会生成本地 DuckDB（约 8 万订单，时间范围 **2024-01-01 ~ 2025-06-30**）。  
默认使用关键词召回；需要向量 RAG 时再执行不带 `--skip-rag` 的初始化。

### 4. 单元测试（不调用 LLM）

```bash
python -m pytest tests/unit/ -v
```

### 5. 启动 Demo

```bash
streamlit run demo/app.py
```

示例问法：

- `查2024年10月每天的GMV`
- `查GMV`（触发澄清）
- `浙江省新客数按类目`

侧边栏支持：**结束当前会话（归档历史）**、只读回溯历史、新对话。

---

## 项目结构

```
data-agent/
├── config/                 # metrics.yaml / tables.yaml / settings.yaml
├── data/
│   ├── mock/               # Mock 数据生成脚本
│   ├── warehouse.duckdb    # 本地库（gitignore）
│   └── chat_history/       # Demo 会话归档（gitignore）
├── src/
│   ├── models/             # QueryDSL、AgentState
│   ├── metric_store/       # 指标白名单
│   ├── rag/                # 召回（关键词 / Chroma）
│   ├── nl2dsl/             # Prompt、LLM 生成、DSLValidator
│   ├── dsl2sql/            # 编译器、TimeParser
│   ├── executor/           # EXPLAIN + 执行
│   ├── agent/              # LangGraph 图与节点
│   ├── llm.py              # 模型工厂
│   └── extensions/         # L3 Protocol（未实现）
├── demo/app.py             # Streamlit
├── tests/
│   ├── unit/               # 单测（零 Token）
│   └── e2e/golden_cases.json
├── scripts/init_db.py
├── scripts/run_eval.py
└── requirements.txt
```

---

## 如何评估取数准确率

简历里的「取数准确率」建议按**黄金测试集端到端通过率**定义，而不是凭感觉。

### 定义

对每条 Case，调用完整 Agent（`graph.invoke`），按标注比对，例如：

| 检查项 | 含义 |
|--------|------|
| `expected_metric` | 是否命中正确指标 |
| `expected_time_range` | 时间区间是否正确 |
| `expected_dimensions` / `time_grain` | 维度与粒度是否正确 |
| `expected_clarification` | 是否应进入澄清 |
| SQL 可执行 | EXPLAIN / 查询是否成功 |

**取数准确率 = 通过 Case 数 / 总 Case 数**

可选分层指标：

- **指标命中率**：metric_id 正确占比  
- **DSL 结构正确率**：时间/维度/粒度全对占比  
- **澄清召回率**：该澄清的 Case 是否触发澄清  
- **执行成功率**：生成 SQL 能跑通的占比  

### 两套评测（省 Token）

| 类型 | 命令 | 是否调 LLM | 用途 |
|------|------|------------|------|
| 单元测试 | `pytest tests/unit/ -v` | 否 | 日常开发、CI |
| 端到端 | `python scripts/run_eval.py` | 是 | 版本迭代时统计准确率 |

```bash
# 全量（约 40 条，消耗 Token）
python scripts/run_eval.py

# 只跑某一类
python scripts/run_eval.py --category ambiguous_time

# 只跑指定 ID
python scripts/run_eval.py --ids TC001,TC019,TC020
```

黄金 Case 见 [`tests/e2e/golden_cases.json`](tests/e2e/golden_cases.json)，覆盖：标准取数、模糊时间、指标歧义、多维度、边界异常。

> 未跑完端到端前，请勿在简历写死准确率数字；跑出结果后再填写。

---

## 已沉淀的 BadCase（真实踩坑）

1. **`ORDER BY date` 幻觉**  
   模型写 `date`，SELECT 别名是 `day` → 编译器做字段映射与兜底。

2. **`time_range: []`**  
   空数组无法通过二元组 Schema → Pydantic 收成 `null`，业务层从用户原文补时间。

3. **API 529 Overloaded**  
   上游过载与问法无关 → 错误文案与「请换问法」分离。

---

## 关键设计摘要

- **DSL 校验分层**：Pydantic 只做结构；白名单必须在外部 `DSLValidator`（因 `field_validator` 拿不到 MetricStore）。
- **澄清轮跳过重复召回**：复用 `state["rag_context"]`。
- **TimeParser**：业务年份由数据范围动态推断，不硬编码。
- **会话**：`thread_id` + MemorySaver；Demo 归档到本地 JSON，历史只读不回灌模型上下文。

---

## 范围说明（诚实边界）

**已实现：** L2 可控取数主链路、澄清、Demo、单测与评测脚本。  

**未实现（仅 Protocol 预留）：** 异常检测、维度归因、自动报告。  

**刻意不做：** dbt / DataHub / Airflow / 多租户权限 —— 与本 POC「智能可控取数」目标无关。

---

## License

MIT
