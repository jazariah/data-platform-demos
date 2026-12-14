"""
NL-to-SQL Generator
-------------------
Loads prompt templates, injects schema context, calls LLM.
"""

from pathlib import Path
from typing import Optional

from app.schema.discovery import get_schema_context
from app.services.cache import get_cached_sql, set_cached_sql
from app.services.llm import get_llm_provider

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


def _load_template(name: str) -> str:
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8")


async def generate_sql(question: str, use_cache: bool = True) -> dict:
    """
    Convert natural language question to validated-ready SQL string.

    Returns dict with: sql, cached (bool), provider info in metadata.
    """
    # Check cache first — saves LLM latency and cost
    if use_cache:
        cached = get_cached_sql(question)
        if cached:
            return {"sql": cached, "cached": True}

    schema = get_schema_context()
    template = _load_template("nl_to_sql.txt")
    prompt = template.format(schema=schema, question=question.strip())

    llm = get_llm_provider()
    raw_sql = await llm.complete(
        prompt,
        system="You are a DuckDB SQL expert. Output only SQL, no markdown.",
    )

    # Clean common LLM artifacts
    sql = raw_sql.strip()
    if sql.startswith("```"):
        lines = sql.split("\n")
        sql = "\n".join(
            line for line in lines if not line.strip().startswith("```")
        ).strip()

    set_cached_sql(question, sql)
    return {"sql": sql, "cached": False}


async def explain_sql(sql: str) -> str:
    """Generate a beginner-friendly explanation of the SQL query."""
    schema = get_schema_context()
    template = _load_template("explain_sql.txt")
    prompt = template.format(schema=schema, sql=sql)

    llm = get_llm_provider()
    return await llm.complete(prompt)
