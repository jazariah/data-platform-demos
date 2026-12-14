"""
Database Service
----------------
Executes validated read-only SQL against DuckDB and returns results.
"""

import time
from typing import Any, Dict, List, Optional

import duckdb

from app.config import get_settings
from app.safety.sql_validator import SQLValidationError, validate_sql


def execute_query(sql: str) -> Dict[str, Any]:
    """
    Run validated SQL and return rows + metadata.

    Returns:
        columns: list of column names
        rows: list of dicts
        row_count: int
        execution_time_ms: float
        sql: final SQL (after safety LIMIT injection)
    """
    settings = get_settings()
    safe_sql = validate_sql(sql)

    conn = duckdb.connect(settings.database_path, read_only=True)
    start = time.perf_counter()

    try:
        result = conn.execute(safe_sql)
        df = result.fetchdf()
        elapsed_ms = (time.perf_counter() - start) * 1000

        columns = list(df.columns)
        # Convert to JSON-serializable types
        rows = df.astype(object).where(df.notna(), None).to_dict(orient="records")

        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "execution_time_ms": round(elapsed_ms, 2),
            "sql": safe_sql,
        }
    except SQLValidationError:
        raise
    except Exception as e:
        raise RuntimeError(f"Query execution failed: {e}") from e
    finally:
        conn.close()


def check_database_ready() -> bool:
    """True if database file exists and has tables."""
    settings = get_settings()
    path = settings.database_path
    if not path or not __import__("os").path.exists(path):
        return False
    try:
        conn = duckdb.connect(path, read_only=True)
        count = conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'main'"
        ).fetchone()[0]
        conn.close()
        return count > 0
    except Exception:
        return False
