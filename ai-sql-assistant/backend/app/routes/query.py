"""
Query API Routes
----------------
POST /query     — NL question → SQL → execute → results
POST /execute   — Run user-provided SQL (still validated)
GET  /schema    — Database schema for UI
GET  /health    — Health check + DB status
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import get_settings
from app.safety.sql_validator import SQLValidationError, validate_sql
from app.schema.discovery import get_schema_context, get_schema_json
from app.services.chart_recommender import recommend_chart
from app.services.database import check_database_ready, execute_query
from app.services.sql_generator import explain_sql, generate_sql

router = APIRouter()


class QueryRequest(BaseModel):
    """Natural language question from the UI."""

    question: str = Field(..., min_length=3, max_length=2000)
    explain: bool = False
    skip_cache: bool = False


class ExecuteRequest(BaseModel):
    """Direct SQL execution (power users / edited SQL)."""

    sql: str = Field(..., min_length=5, max_length=10000)
    explain: bool = False


class QueryResponse(BaseModel):
    question: Optional[str] = None
    sql: str
    columns: List[str]
    rows: List[Dict[str, Any]]
    row_count: int
    execution_time_ms: float
    cached: bool = False
    explanation: Optional[str] = None
    chart: Optional[Dict[str, Any]] = None


@router.get("/health")
async def health():
    """Liveness probe for Docker."""
    settings = get_settings()
    db_ready = check_database_ready()
    return {
        "status": "ok",
        "database_ready": db_ready,
        "llm_provider": settings.llm_provider,
        "llm_model": _model_name(settings),
    }


def _model_name(settings) -> str:
    mapping = {
        "ollama": settings.ollama_model,
        "openai": settings.openai_model,
        "anthropic": settings.anthropic_model,
        "openrouter": settings.openrouter_model,
        "llamacpp": settings.llamacpp_model,
    }
    return mapping.get(settings.llm_provider, "unknown")


@router.get("/schema")
async def schema():
    """Return structured schema for the frontend."""
    return {
        "tables": get_schema_json(),
        "markdown": get_schema_context(),
    }


@router.post("/query", response_model=QueryResponse)
async def natural_language_query(req: QueryRequest):
    """
    Full pipeline: question → LLM SQL → validate → execute → chart hint.
    """
    if not check_database_ready():
        raise HTTPException(
            status_code=503,
            detail="Database not ready. Wait for data initialization.",
        )

    try:
        gen = await generate_sql(req.question, use_cache=not req.skip_cache)
        raw_sql = gen["sql"]
        cached = gen["cached"]
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {e}") from e

    try:
        result = execute_query(raw_sql)
    except SQLValidationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    explanation = None
    if req.explain:
        try:
            explanation = await explain_sql(result["sql"])
        except Exception:
            explanation = "Explanation unavailable."

    chart = recommend_chart(result["columns"], result["rows"])

    return QueryResponse(
        question=req.question,
        sql=result["sql"],
        columns=result["columns"],
        rows=result["rows"],
        row_count=result["row_count"],
        execution_time_ms=result["execution_time_ms"],
        cached=cached,
        explanation=explanation,
        chart=chart,
    )


@router.post("/execute", response_model=QueryResponse)
async def execute_sql(req: ExecuteRequest):
    """Execute user-edited SQL (still passes safety validation)."""
    if not check_database_ready():
        raise HTTPException(status_code=503, detail="Database not ready.")

    try:
        validate_sql(req.sql)  # Pre-check before execute
        result = execute_query(req.sql)
    except SQLValidationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    explanation = None
    if req.explain:
        try:
            explanation = await explain_sql(result["sql"])
        except Exception:
            pass

    chart = recommend_chart(result["columns"], result["rows"])

    return QueryResponse(
        sql=result["sql"],
        columns=result["columns"],
        rows=result["rows"],
        row_count=result["row_count"],
        execution_time_ms=result["execution_time_ms"],
        chart=chart,
        explanation=explanation,
    )


@router.post("/validate")
async def validate_only(req: ExecuteRequest):
    """Validate SQL without executing — useful for UI live checks."""
    try:
        safe = validate_sql(req.sql)
        return {"valid": True, "sql": safe}
    except SQLValidationError as e:
        return {"valid": False, "error": str(e)}
