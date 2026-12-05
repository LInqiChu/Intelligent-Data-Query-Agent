# DataAgent

A personal proof of concept inspired by enterprise DataAgent design. It answers questions with **NL2DSL → DSL2SQL** so the model does not write SQL directly, which keeps hallucinations low.

Built for a local simulated e-commerce dataset:

- A metric allowlist (MetricStore)
- Natural language → a controlled DSL
- Template-compiled SQL executed in DuckDB
- A LangGraph clarification state machine
- A Streamlit multi-turn chat with session history

> This is a lightweight implementation you can run locally. It does **not** include an enterprise warehouse, dbt, DataHub, an authorization system, or L3 attribution reports (only an extension interface is reserved).

---

## Why not raw Text2SQL

| Raw Text2SQL | This project |
|-------------|--------------|
| The model writes SQL directly | The model only emits a structured DSL |
| Wrong definitions and columns are hard to repair | Pydantic plus a business allowlist reject them |
| Dialect and column-name hallucinations are common | SQL is generated deterministically by a compiler |
| Results are hard to explain | The demo shows the reply, the SQL, and the table |

---

## Architecture

```
User question in natural language
    → metadata recall (keywords / optional vector RAG)
    → NL2DSL (LLM → QueryDSL JSON)
    → Pydantic structural checks + DSLValidator business checks
         ├─ needs clarification → LangGraph clarify → user confirms → run again
         └─ executable → DSL2SQL compile → EXPLAIN → DuckDB → show results
```

Core idea: **the model handles meaning; the code handles determinism.**

---

## Stack

| Layer | Technology |
|------|------|
| Agent | LangGraph + MemorySaver |
| LLM | Gemini / OpenAI-compatible API (configurable) |
| Semantic layer | Custom MetricStore (YAML) |
| Recall | Keyword synonyms (default) / Chroma vectors (optional) |
| Engine | DuckDB |
| Validation | Pydantic + DSLValidator |
| Demo | Streamlit |
| Tests | pytest + golden cases |

---

## Quick start

### 1. Install

```bash
git clone <your-repo-url>
cd data-agent
pip install -r requirements.txt
```

### 2. Configure the API key

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `.env` (**do not** commit a real key to GitHub):

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.6-flash
```

OpenAI-compatible APIs (DeepSeek and others) work too. Set `LLM_PROVIDER` to `openai` and fill in the matching variables.

### 3. Initialize data (zero tokens recommended)

```bash
python scripts/init_db.py --skip-rag
```

This creates a local DuckDB database (about 80,000 orders, from **2024-01-01 through 2025-06-30**).  
Keyword recall is the default. Run initialization without `--skip-rag` only if you want vector RAG.

### 4. Unit tests (no LLM calls)

```bash
python -m pytest tests/unit/ -v
```

### 5. Start the demo

```bash
streamlit run demo/app.py
```

Example questions:

- `daily GMV for October 2024`
- `show GMV` (triggers clarification)
- `new customers in Zhejiang by category`

The sidebar can **end the current session (archive history)**, open a past session read-only, or start a new chat.

---

## Project layout

```
data-agent/
├── config/                 # metrics.yaml / tables.yaml / settings.yaml
├── data/
│   ├── mock/               # mock data generator
│   ├── warehouse.duckdb    # local database (gitignored)
│   └── chat_history/       # archived demo sessions (gitignored)
├── src/
│   ├── models/             # QueryDSL, AgentState
│   ├── metric_store/       # metric allowlist
│   ├── rag/                # recall (keywords / Chroma)
│   ├── nl2dsl/             # prompts, LLM generation, DSLValidator
│   ├── dsl2sql/            # compiler, TimeParser
│   ├── executor/           # EXPLAIN + execution
│   ├── agent/              # LangGraph graph and nodes
│   ├── llm.py              # model factory
│   └── extensions/         # L3 protocol (not implemented)
├── demo/app.py             # Streamlit
├── tests/
│   ├── unit/               # unit tests (zero tokens)
│   └── e2e/golden_cases.json
├── scripts/init_db.py
├── scripts/run_eval.py
└── requirements.txt
```

---

## How to measure query accuracy

Treat “query accuracy” as the **end-to-end pass rate on the golden set**, not a guess.

### Definition

For each case, call the full agent (`graph.invoke`) and compare it with the labels, for example:

| Check | Meaning |
|--------|------|
| `expected_metric` | Whether the correct metric was chosen |
| `expected_time_range` | Whether the date range is correct |
| `expected_dimensions` / `time_grain` | Whether dimensions and grain are correct |
| `expected_clarification` | Whether the case should ask a clarifying question |
| SQL runs | Whether EXPLAIN / the query succeeds |

**Query accuracy = passed cases / total cases**

Optional breakdowns:

- **Metric hit rate**: share of cases with the correct `metric_id`
- **DSL structure rate**: share where time, dimensions, and grain are all correct
- **Clarification recall**: share of clarification cases that actually clarify
- **Execution success rate**: share of generated SQL that runs

### Two evaluation modes (to save tokens)

| Type | Command | Calls the LLM | Use |
|------|------|------------|------|
| Unit tests | `pytest tests/unit/ -v` | No | Day-to-day development and CI |
| End to end | `python scripts/run_eval.py` | Yes | Accuracy when you cut a version |

```bash
# Full set (about 40 cases, spends tokens)
python scripts/run_eval.py

# One category
python scripts/run_eval.py --category ambiguous_time

# Specific IDs
python scripts/run_eval.py --ids TC001,TC019,TC020
```

Golden cases live in [`tests/e2e/golden_cases.json`](tests/e2e/golden_cases.json). They cover standard queries, ambiguous time, metric ambiguity, multiple dimensions, and edge cases.

> Do not put a fixed accuracy number in a resume until the end-to-end run has finished. Fill it in after you have results.

---

## Known bad cases

1. **`ORDER BY date` hallucination**  
   The model writes `date`, but the SELECT alias is `day`. The compiler maps the field and falls back when it cannot.

2. **`time_range: []`**  
   An empty array fails the two-date schema. Pydantic turns it into `null`, and the business layer fills the range from the user’s text.

3. **API 529 Overloaded**  
   An upstream overload is unrelated to the wording. The error copy is kept separate from “try rephrasing the question.”

---

## Design notes

- **Layered DSL checks**: Pydantic checks structure only. The allowlist lives in `DSLValidator`, because a `field_validator` cannot see the MetricStore.
- **Clarification turns skip recall**: they reuse `state["rag_context"]`.
- **TimeParser**: the business year is inferred from the data range, not hardcoded.
- **Sessions**: `thread_id` + MemorySaver. The demo archives chats to local JSON. History is read-only and is not fed back into the model context.

---

## Scope

**Implemented:** the L2 controlled query path, clarification, the demo, unit tests, and the evaluation script.

**Not implemented (protocol only):** anomaly detection, dimension attribution, and automatic reports.

**Left out on purpose:** dbt, DataHub, Airflow, and multi-tenant permissions. They are outside this proof of concept’s goal of controlled querying.

---

## License

MIT
