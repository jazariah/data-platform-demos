"""SQL safety — read-only validation before execution."""

from app.safety.sql_validator import SQLValidationError, validate_sql

__all__ = ["validate_sql", "SQLValidationError"]
