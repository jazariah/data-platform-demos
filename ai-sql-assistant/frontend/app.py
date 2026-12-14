"""
Streamlit Frontend — AI Powered SQL Assistant
-----------------------------------------------
Educational demo UI: ask questions, view SQL, results, and charts.

Run locally:  streamlit run app.py
In Docker:    see docker-compose.yml (port 8501)
"""

import json
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
API_BASE = f"{BACKEND_URL}/api"

# Example questions for beginners — click to populate the text box
EXAMPLE_QUESTIONS = [
    "Show suspicious insurance claims over $25,000 in Texas",
    "Which providers have the highest fraud scores?",
    "Show failed login spikes in the last 24 hours",
    "Top countries generating malware alerts",
    "Which states have the highest average claim amount?",
    "Top 10 suspicious claims by fraud score",
    "Average fraud score by claim type",
    "Show malware alerts by country",
]

# Prompt templates users can start from
PROMPT_TEMPLATES = {
    "Top N analysis": "Show top {n} {entity} by {metric}",
    "Time filter": "Show {event} in the last {hours} hours",
    "Geographic": "Show {metric} grouped by {location}",
    "Threshold": "Show records where {column} > {value}",
}


# ---------------------------------------------------------------------------
# Page setup & session state
# ---------------------------------------------------------------------------
def init_session_state():
    """Persist query history and UI preferences across reruns."""
    defaults = {
        "history": [],       # List of past queries
        "dark_mode": False,
        "last_result": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def apply_theme():
    """Inject CSS for light/dark mode."""
    if st.session_state.get("dark_mode"):
        st.markdown(
            """
            <style>
            .stApp { background-color: #0e1117; color: #fafafa; }
            .sql-box {
                background: #1a1f2e; padding: 1rem; border-radius: 8px;
                font-family: monospace; border-left: 4px solid #4da6ff;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <style>
            .sql-box {
                background: #f0f4f8; padding: 1rem; border-radius: 8px;
                font-family: monospace; border-left: 4px solid #0066cc;
            }
            .metric-card {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                padding: 1rem; border-radius: 10px; color: white;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------
def api_health() -> Optional[Dict]:
    try:
        r = requests.get(f"{API_BASE}/health", timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.RequestException:
        return None


def api_query(question: str, explain: bool = False, skip_cache: bool = False) -> Dict:
    r = requests.post(
        f"{API_BASE}/query",
        json={"question": question, "explain": explain, "skip_cache": skip_cache},
        timeout=180,
    )
    r.raise_for_status()
    return r.json()


def api_execute(sql: str, explain: bool = False) -> Dict:
    r = requests.post(
        f"{API_BASE}/execute",
        json={"sql": sql, "explain": explain},
        timeout=60,
    )
    r.raise_for_status()
    return r.json()


def api_schema() -> Optional[Dict]:
    try:
        r = requests.get(f"{API_BASE}/schema", timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.RequestException:
        return None


# ---------------------------------------------------------------------------
# Visualization
# ---------------------------------------------------------------------------
def render_chart(df: pd.DataFrame, chart_config: Dict[str, Any]):
    """Build Plotly chart from backend recommendation."""
    if df.empty or not chart_config:
        return

    ctype = chart_config.get("chart_type")
    title = chart_config.get("title", "Chart")

    try:
        if ctype == "line":
            fig = px.line(df, x=chart_config["x"], y=chart_config["y"], title=title)
        elif ctype == "bar":
            fig = px.bar(df, x=chart_config["x"], y=chart_config["y"], title=title)
        elif ctype == "pie":
            fig = px.pie(
                df,
                names=chart_config["labels"],
                values=chart_config["values"],
                title=title,
            )
        elif ctype == "scatter":
            fig = px.scatter(df, x=chart_config["x"], y=chart_config["y"], title=title)
        else:
            return
        fig.update_layout(margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.warning(f"Could not render chart: {e}")


# ---------------------------------------------------------------------------
# UI sections
# ---------------------------------------------------------------------------
def sidebar():
    """Sidebar: settings, examples, schema, history."""
    with st.sidebar:
        st.title("⚙️ Settings")

        st.session_state.dark_mode = st.toggle("Dark mode", value=st.session_state.dark_mode)

        health = api_health()
        if health:
            st.success("Backend connected")
            st.caption(f"LLM: **{health.get('llm_provider')}** / `{health.get('llm_model')}`")
            if not health.get("database_ready"):
                st.warning("Database initializing…")
        else:
            st.error("Backend unreachable")
            st.caption(f"Expected: `{BACKEND_URL}`")

        st.divider()
        st.subheader("📋 Example questions")
        for q in EXAMPLE_QUESTIONS:
            if st.button(q, key=f"ex_{hash(q)}", use_container_width=True):
                st.session_state.pending_question = q

        st.divider()
        st.subheader("📝 Prompt templates")
        for name, tmpl in PROMPT_TEMPLATES.items():
            st.caption(f"**{name}:** `{tmpl}`")

        st.divider()
        with st.expander("🗄️ Database schema"):
            schema = api_schema()
            if schema:
                st.markdown(schema.get("markdown", "No schema"))
            else:
                st.info("Schema unavailable")

        st.divider()
        st.subheader("📜 Query history")
        if st.session_state.history:
            for i, item in enumerate(reversed(st.session_state.history[-10:])):
                with st.expander(item.get("question", item.get("sql", ""))[:50]):
                    st.code(item.get("sql", ""), language="sql")
                    st.caption(f"{item.get('row_count', 0)} rows · {item.get('time_ms', 0)} ms")
        else:
            st.caption("No queries yet")


def main_content():
    st.title("🔍 AI Powered SQL Assistant")
    st.markdown(
        "Ask questions in plain English — the AI generates **DuckDB SQL**, "
        "runs it safely (read-only), and shows results with optional charts."
    )

    col1, col2 = st.columns([3, 1])
    with col1:
        default_q = st.session_state.pop("pending_question", "")
        question = st.text_area(
            "Your question",
            value=default_q,
            height=100,
            placeholder="e.g. Show top fraudulent providers in California",
        )
    with col2:
        explain = st.checkbox("Explain SQL", help="LLM explains the generated query")
        skip_cache = st.checkbox("Skip cache", help="Force fresh LLM generation")
        run_nl = st.button("🚀 Ask AI", type="primary", use_container_width=True)

    # Optional: run edited SQL directly
    with st.expander("✏️ Advanced: run custom SQL (read-only)"):
        custom_sql = st.text_area("SQL", height=120, placeholder="SELECT ...")
        run_sql = st.button("▶️ Execute SQL")

    # --- Execute natural language query ---
    if run_nl and question.strip():
        with st.spinner("Generating SQL and running query…"):
            try:
                t0 = time.perf_counter()
                result = api_query(question.strip(), explain=explain, skip_cache=skip_cache)
                elapsed = (time.perf_counter() - t0) * 1000
                st.session_state.last_result = result
                _record_history(question, result, elapsed)
                _display_results(result, question)
            except requests.HTTPError as e:
                detail = e.response.json().get("detail", str(e)) if e.response else str(e)
                st.error(f"Error: {detail}")
            except requests.RequestException as e:
                st.error(f"Connection error: {e}")

    elif run_sql and custom_sql.strip():
        with st.spinner("Executing SQL…"):
            try:
                result = api_execute(custom_sql.strip(), explain=explain)
                st.session_state.last_result = result
                _record_history(custom_sql[:80], result, result.get("execution_time_ms", 0))
                _display_results(result, None)
            except requests.HTTPError as e:
                detail = e.response.json().get("detail", str(e)) if e.response else str(e)
                st.error(f"Error: {detail}")

    # Show last result on rerun without re-querying
    elif st.session_state.last_result and not run_nl:
        pass  # Results stay visible from session state


def _record_history(question: str, result: Dict, elapsed_ms: float):
    st.session_state.history.append(
        {
            "question": question,
            "sql": result.get("sql", ""),
            "row_count": result.get("row_count", 0),
            "time_ms": result.get("execution_time_ms", elapsed_ms),
            "timestamp": datetime.now().isoformat(),
        }
    )


def _display_results(result: Dict, question: Optional[str]):
    """Render SQL, metrics, table, chart, explanation, CSV download."""

    # Metrics row
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Rows", result.get("row_count", 0))
    m2.metric("Time (ms)", f"{result.get('execution_time_ms', 0):.1f}")
    m3.metric("Cached", "Yes" if result.get("cached") else "No")
    m4.metric("Columns", len(result.get("columns", [])))

    st.subheader("Generated SQL")
    cache_badge = " *(from cache)*" if result.get("cached") else ""
    st.code(result.get("sql", ""), language="sql")
    if cache_badge:
        st.caption(cache_badge)

    if result.get("explanation"):
        st.subheader("💡 Explanation")
        st.markdown(result["explanation"])

    # Results table
    rows = result.get("rows", [])
    cols = result.get("columns", [])
    if rows:
        df = pd.DataFrame(rows)
        st.subheader("📊 Results")
        st.dataframe(df, use_container_width=True, hide_index=True)

        # CSV download
        csv = df.to_csv(index=False)
        st.download_button(
            "⬇️ Download CSV",
            csv,
            file_name="query_results.csv",
            mime="text/csv",
        )

        # Auto chart
        chart_cfg = result.get("chart")
        if chart_cfg:
            st.subheader("📈 Visualization")
            render_chart(df, chart_cfg)
    else:
        st.info("Query returned no rows.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(
        page_title="AI SQL Assistant",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_session_state()
    apply_theme()
    sidebar()
    main_content()

    st.divider()
    st.caption(
        "Educational demo · Read-only SQL · DuckDB · "
        "[Architecture](https://github.com) — extend with Spark, Iceberg, RAG, and more."
    )


if __name__ == "__main__":
    main()
