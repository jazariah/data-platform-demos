"""
SQL Safety Layer
----------------
Blocks destructive statements and enforces read-only analytics queries.

Educational note: Never trust LLM-generated SQL blindly. Always validate
before execution, even in demo environments.
"""

import re
from typing import List

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import DML, Keyword


# Dangerous keywords — case-insensitive whole-word match
BLOCKED_KEYWORDS: List[str] = [
        "DROP",
        "DELETE",
        "TRUNCATE",
        "INSERT",
        "UPDATE",
        "ALTER",
        "CREATE",
        "REPLACE",
        "MERGE",
        "GRANT",
        "REVOKE",
        "ATTACH",
        "DETACH",
        "COPY",
        "EXPORT",
        "IMPORT",
        "LOAD",
        "INSTALL",
        "PRAGMA",
        "CALL",
        "EXEC",
        "EXECUTE",
]

# DuckDB-specific patterns that can write or exfiltrate data
BLOCKED_PATTERNS: List[str] = [
        r";\s*\w",  # multiple statements (statement chaining)
        r"INTO\s+OUTFILE",
        r"INTO\s+CSV",
        r"read_csv\s*\(",
        r"read_parquet\s*\(",
        r"glob\s*\(",
]


class SQLValidationError(Exception):
    """Raised when generated SQL fails safety checks."""


def _strip_sql_comments(sql: str) -> str:
    """Remove line and block comments so they cannot hide malicious tokens."""
    sql = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.DOTALL)
    return sql


def _first_token_type(statement: Statement):
    """Return the token type of the first meaningful keyword."""
    for token in statement.tokens:
        if token.is_whitespace or token.ttype in (sqlparse.tokens.Comment,):
            continue
        return token.ttype, str(token).upper()
    return None, None


def validate_sql(sql: str) -> str:
    """
    Validate and normalize SQL for safe read-only execution.

    Returns cleaned SQL on success; raises SQLValidationError on failure.
    """
    if not sql or not sql.strip():
        raise SQLValidationError("Empty SQL query.")

    cleaned = _strip_sql_comments(sql.strip())
    # Remove markdown code fences if the model wrapped output
    cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip().rstrip(";")

    upper = cleaned.upper()

    # Block dangerous keywords anywhere in the query
    for keyword in BLOCKED_KEYWORDS:
        if re.search(rf"\b{keyword}\b", upper):
            raise SQLValidationError(
                f"Blocked keyword '{keyword}'. Only read-only SELECT queries are allowed."
            )

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, upper, re.IGNORECASE):
            raise SQLValidationError(
                f"Blocked pattern detected. Query may attempt file I/O or multi-statement execution."
            )

    # Parse with sqlparse — ensures we have valid SQL structure
    statements = sqlparse.parse(cleaned)
    if len(statements) != 1:
        raise SQLValidationError(
            f"Exactly one SQL statement required; found {len(statements)}."
        )

    stmt = statements[0]
    ttype, first_word = _first_token_type(stmt)

    # Must start with SELECT or WITH (CTE)
    if first_word not in ("SELECT", "WITH"):
        raise SQLValidationError(
            f"Only SELECT (or WITH ... SELECT) queries allowed. Got: {first_word or 'unknown'}"
        )

    # WITH must eventually contain SELECT
    if first_word == "WITH" and "SELECT" not in upper:
        raise SQLValidationError("CTE queries must contain a SELECT statement.")

    # Enforce LIMIT for unbounded scans (demo safety — max 10k rows)
    if "LIMIT" not in upper:
        cleaned = f"{cleaned} LIMIT 10000"

    return cleaned
