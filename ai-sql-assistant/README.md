# AI Powered SQL Assistant

A **beginner-friendly, Docker-based demo** that turns natural language questions into SQL, executes them safely against DuckDB, and displays results with optional charts.

Perfect for learning **NL-to-SQL**, **local LLMs**, and **AI-assisted analytics**.

![Architecture](https://img.shields.io/badge/Stack-FastAPI%20%2B%20Streamlit%20%2B%20DuckDB%20%2B%20Ollama-blue)

---

## Quick Start

```bash
# 1. Clone and enter the project
cd "AI powered SQL assistannt"

# 2. Copy environment config
cp .env.example .env

# 3. Start everything
docker compose up --build

# 4. Pull the default LLM model (first time only — ~4GB)
docker compose exec ollama ollama pull mistral

# 5. Open the app
open http://localhost:8501
```

| Service   | URL                        |
|-----------|----------------------------|
| Streamlit UI | http://localhost:8501   |
| FastAPI docs | http://localhost:8000/docs |
| Ollama API   | http://localhost:11434  |

---

## Example Questions

Try these in the UI:

- *Show suspicious insurance claims over $25,000 in Texas*
- *Which providers have the highest fraud scores?*
- *Show failed login spikes in the last 24 hours*
- *Top countries generating malware alerts*
- *Which states have the highest average claim amount?*
- *Top 10 suspicious claims by fraud score*
- *Average fraud score by claim type*

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Frontend                        │
│  • Natural language input    • SQL display                   │
│  • Results table             • Plotly charts                 │
│  • Query history             • CSV download                  │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP
┌──────────────────────────▼──────────────────────────────────┐
│                    FastAPI Backend                             │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────────┐ │
│  │ NL-to-SQL   │  │ SQL Safety   │  │ Chart Recommender   │ │
│  │ Generator   │  │ Validator    │  │ (Plotly hints)      │ │
│  └──────┬──────┘  └──────────────┘  └─────────────────────┘ │
│         │                                                      │
│  ┌──────▼──────┐  ┌──────────────┐  ┌─────────────────────┐ │
│  │ LLM Layer   │  │ Schema       │  │ Semantic Cache      │ │
│  │ (pluggable) │  │ Discovery    │  │ (optional)          │ │
│  └──────┬──────┘  └──────────────┘  └─────────────────────┘ │
└─────────┼────────────────────────────────────────────────────┘
          │
┌─────────▼─────────┐     ┌──────────────────┐
│     Ollama        │     │  DuckDB          │
│  (local LLM)      │     │  analytics.duckdb│
└───────────────────┘     └──────────────────┘
```

### Request flow

1. User types a question in Streamlit
2. Frontend `POST /api/query` → FastAPI
3. Backend checks **semantic cache** (exact question match)
4. If miss: build prompt with **full schema + samples** → call LLM
5. **SQL safety layer** validates (read-only, no DROP/DELETE, single statement)
6. Execute against **DuckDB** (read-only connection)
7. Return rows + execution time + **chart recommendation**
8. Frontend renders table, optional Plotly chart, CSV download

---

## Project Structure

```
.
├── docker-compose.yml      # Orchestrates all services
├── .env.example            # Configuration template
├── Makefile                # Convenience commands
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI entry
│       ├── config.py            # Environment settings
│       ├── routes/query.py      # API endpoints
│       ├── services/
│       │   ├── llm.py           # Multi-provider LLM layer
│       │   ├── sql_generator.py # NL-to-SQL
│       │   ├── database.py      # DuckDB execution
│       │   ├── chart_recommender.py
│       │   └── cache.py         # Query cache
│       ├── safety/sql_validator.py
│       ├── schema/discovery.py
│       └── prompts/             # LLM prompt templates
├── frontend/
│   ├── Dockerfile
│   └── app.py                   # Streamlit UI
├── scripts/
│   ├── generate_data.py         # Synthetic data
│   └── start.sh
└── data/
    └── analytics.duckdb       # Created on first run
```

---

## How AI SQL Generation Works

1. **Schema discovery** introspects DuckDB (`information_schema`) and builds a markdown description with column types and sample rows.

2. **Prompt template** (`backend/app/prompts/nl_to_sql.txt`) injects:
   - Full schema
   - Table descriptions (fraud vs security context)
   - DuckDB-specific rules
   - The user's question

3. **LLM** returns raw SQL (temperature 0.1 for consistency).

4. **Safety validator** strips comments, blocks dangerous keywords, enforces `SELECT`/`WITH` only, auto-adds `LIMIT 10000`.

5. **Execution** uses a read-only DuckDB connection.

### Improving prompts

Edit `backend/app/prompts/nl_to_sql.txt`:

- Add more **example mappings** for your domain vocabulary
- Add **join hints** between tables
- Tighten rules (e.g. always filter by date range)

Edit `backend/app/schema/discovery.py` → `TABLE_DESCRIPTIONS` for richer context.

---

## Switching LLM Providers

Set `LLM_PROVIDER` in `.env`:

| Provider    | `LLM_PROVIDER` | Required variables        |
|-------------|----------------|---------------------------|
| Ollama      | `ollama`       | `OLLAMA_MODEL` (default)  |
| OpenAI      | `openai`       | `OPENAI_API_KEY`          |
| Anthropic   | `anthropic`    | `ANTHROPIC_API_KEY`       |
| OpenRouter  | `openrouter`   | `OPENROUTER_API_KEY`      |
| llama.cpp   | `llamacpp`     | `LLAMACPP_BASE_URL`       |

### Recommended local models (Ollama)

Good for NL-to-SQL (smaller = faster on laptops):

```bash
ollama pull mistral        # Balanced default (~4GB)
ollama pull llama3.2:3b    # Very fast, smaller
ollama pull phi3           # Microsoft Phi-3
ollama pull codellama      # Code-oriented
ollama pull deepseek-coder # Strong SQL/code generation
```

Set in `.env`:
```env
OLLAMA_MODEL=llama3.2:3b
```

### Cloud providers

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

Restart: `docker compose up -d backend`

---

## SQL Safety

The validator (`backend/app/safety/sql_validator.py`) enforces:

- ✅ Only `SELECT` / `WITH ... SELECT`
- ❌ Blocks `DROP`, `DELETE`, `TRUNCATE`, `INSERT`, `UPDATE`, `ALTER`, etc.
- ❌ Blocks multi-statement queries (`;`)
- ❌ Blocks file I/O patterns (`read_csv`, `COPY`, etc.)
- ✅ Auto-appends `LIMIT 10000` if missing

Even in demos, **never skip validation** for LLM-generated SQL.

---

## Adding New Tables

1. **Extend the data generator** (`scripts/generate_data.py`):
   ```python
   conn.execute("CREATE TABLE my_table (...)")
   # insert rows
   ```

2. **Add a description** in `backend/app/schema/discovery.py`:
   ```python
   TABLE_DESCRIPTIONS["my_table"] = "What this table contains..."
   ```

3. **Regenerate data**:
   ```bash
   make data
   # or
   docker compose run --rm data-init
   ```

4. **Update prompts** with example questions for the new table.

---

## Features

| Feature              | Status |
|----------------------|--------|
| NL → SQL             | ✅     |
| SQL display          | ✅     |
| Read-only safety     | ✅     |
| Results table        | ✅     |
| Execution time       | ✅     |
| Auto charts (Plotly) | ✅     |
| Query history        | ✅     |
| SQL explanation      | ✅     |
| CSV download         | ✅     |
| Dark mode            | ✅     |
| Prompt templates     | ✅     |
| Semantic cache       | ✅     |
| Custom SQL execution | ✅     |

---

## Local Development (without Docker)

```bash
# Generate data
pip install duckdb
python scripts/generate_data.py

# Terminal 1 — backend
cd backend
pip install -r requirements.txt
export DATABASE_PATH=../data/analytics.duckdb
export LLM_PROVIDER=ollama
export OLLAMA_BASE_URL=http://localhost:11434
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
pip install -r requirements.txt
export BACKEND_URL=http://localhost:8000
streamlit run app.py

# Terminal 3 — Ollama (if local)
ollama serve
ollama pull mistral
```

---

## API Reference

| Method | Endpoint        | Description                    |
|--------|-----------------|--------------------------------|
| GET    | `/api/health`   | Health + DB + LLM status       |
| GET    | `/api/schema`   | Database schema                |
| POST   | `/api/query`    | NL question → SQL → results    |
| POST   | `/api/execute`  | Run validated SQL              |
| POST   | `/api/validate` | Validate SQL only              |

Example:
```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Top 5 providers by average fraud score"}'
```

---

## Future Extensions

This demo architecture can evolve into an enterprise analytics assistant:

### Scale-out analytics
- **Apache Spark SQL** — replace DuckDB executor for big data
- **Apache Iceberg** — open table format for data lakes
- Same NL-to-SQL layer; swap `database.py` for Spark session

### Search & metadata
- **OpenSearch** — log analytics alongside structured SQL
- **RAG over metadata** — embed table/column docs for better schema grounding

### Governance
- **Apache Ranger** — column masking, row-level security
- Inject policy context into prompts ("user cannot see SSN")

### Semantic layer
- **dbt metrics / Cube / LookML** — defined metrics the LLM must use
- Reduces hallucinated column names

### Observability
- **Langfuse / OpenTelemetry** — trace every LLM call, latency, token cost
- Log generated SQL + execution time for audit

### Enterprise AI assistant
```
User → Chat UI → Agent (tool use)
                    ├── SQL tool (this project)
                    ├── Search tool (OpenSearch)
                    ├── Docs RAG (data catalog)
                    └── Alerting (PagerDuty)
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Backend unreachable" | Wait for `backend` healthcheck; check `docker compose logs backend` |
| "Database not ready" | Run `docker compose run --rm data-init` |
| LLM timeout | Pull model: `docker compose exec ollama ollama pull mistral` |
| Bad SQL from model | Try `codellama` or `deepseek-coder`; improve prompts |
| Ollama slow on Mac | Use smaller model: `llama3.2:3b` or `phi3` |

---

## License

MIT — use freely for learning and demos.

---

## Learning Goals

After exploring this project, you should understand:

1. How **schema-aware prompting** improves NL-to-SQL accuracy
2. Why **SQL validation** is mandatory for LLM-generated queries
3. How to **swap LLM providers** without changing application logic
4. How a simple architecture scales toward **Spark, Iceberg, and enterprise AI**

Happy querying! 🔍

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
