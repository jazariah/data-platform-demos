"""
Schema Discovery
----------------
Introspects DuckDB tables and builds a human/LLM-readable schema description.

This context is injected into NL-to-SQL prompts so the model knows
column names, types, and sample values.
"""

from typing import Any, Dict, List

import duckdb

from app.config import get_settings

# Educational descriptions help the LLM choose correct tables/columns
TABLE_DESCRIPTIONS: Dict[str, str] = {
    "insurance_claims": (
        "Insurance fraud analytics. Each row is a claim with amount, "
        "fraud_score (0-100, higher = more suspicious), provider, state, and type."
    ),
    "security_logs": (
        "Security event stream: logins, malware alerts, failed auth. "
        "Includes threat_score, severity, country, and event_type."
    ),
}


def _get_connection() -> duckdb.DuckDBPyConnection:
    settings = get_settings()
    return duckdb.connect(settings.database_path, read_only=True)


def get_table_list() -> List[str]:
    """Return all user tables in the database."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'main'
              AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def get_schema_context(sample_rows: int = 3) -> str:
    """
    Build a markdown schema block for the LLM prompt.

    Includes: table descriptions, columns, types, and sample rows.
    """
    conn = _get_connection()
    lines: List[str] = ["## Database Schema (DuckDB)\n"]

    try:
        tables = get_table_list()
        if not tables:
            return "## Database Schema\n\n(No tables found. Run data generation first.)\n"

        for table in tables:
            desc = TABLE_DESCRIPTIONS.get(table, "No description.")
            lines.append(f"### Table: `{table}`")
            lines.append(f"**Description:** {desc}\n")

            # Column metadata
            cols = conn.execute(
                f"""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = '{table}'
                ORDER BY ordinal_position
                """
            ).fetchall()

            lines.append("| Column | Type |")
            lines.append("|--------|------|")
            for col_name, col_type in cols:
                lines.append(f"| {col_name} | {col_type} |")

            # Sample data — helps LLM understand value formats
            try:
                sample = conn.execute(
                    f"SELECT * FROM {table} LIMIT {sample_rows}"
                ).fetchdf()
                if not sample.empty:
                    lines.append("\n**Sample rows:**")
                    lines.append("```")
                    lines.append(sample.to_string(index=False))
                    lines.append("```")
            except Exception:
                pass

            lines.append("")

        # Helpful join hint for multi-table questions
        lines.append(
            "### Notes\n"
            "- Use DuckDB SQL syntax.\n"
            "- Dates in insurance_claims.claim_date are DATE type.\n"
            "- security_logs.timestamp is TIMESTAMP.\n"
            "- fraud_score and threat_score are 0-100 (higher = riskier).\n"
        )
    finally:
        conn.close()

    return "\n".join(lines)


def get_schema_json() -> List[Dict[str, Any]]:
    """Structured schema for API responses."""
    conn = _get_connection()
    result = []
    try:
        for table in get_table_list():
            cols = conn.execute(
                f"""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = '{table}'
                ORDER BY ordinal_position
                """
            ).fetchall()
            result.append(
                {
                    "table": table,
                    "description": TABLE_DESCRIPTIONS.get(table, ""),
                    "columns": [{"name": c[0], "type": c[1]} for c in cols],
                }
            )
    finally:
        conn.close()
    return result
