"""
Chart Recommendation
--------------------
Heuristically picks Plotly chart type from result shape.

Educational note: Real BI tools use column semantics + cardinality;
this demo uses simple rules based on column count and dtypes.
"""

from typing import Any, Dict, List, Optional


def recommend_chart(columns: List[str], rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Suggest chart config for the frontend.

    Returns None if charting doesn't make sense (e.g. single scalar).
    """
    if not columns or not rows or len(rows) < 2:
        return None

    n_cols = len(columns)
    n_rows = len(rows)

    # Detect numeric vs categorical columns from first row
    sample = rows[0]
    numeric_cols = []
    categorical_cols = []
    date_cols = []

    for col in columns:
        val = sample.get(col)
        col_lower = col.lower()
        if val is None:
            continue
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            numeric_cols.append(col)
        elif any(k in col_lower for k in ("date", "time", "timestamp", "day", "month", "year")):
            date_cols.append(col)
        else:
            categorical_cols.append(col)

    # Time series: date + numeric
    if date_cols and numeric_cols:
        return {
            "chart_type": "line",
            "x": date_cols[0],
            "y": numeric_cols[0],
            "title": f"{numeric_cols[0]} over time",
        }

    # Bar chart: category + numeric (top N)
    if categorical_cols and numeric_cols and n_rows <= 50:
        return {
            "chart_type": "bar",
            "x": categorical_cols[0],
            "y": numeric_cols[0],
            "title": f"{numeric_cols[0]} by {categorical_cols[0]}",
        }

    # Pie: few categories, single metric
    if categorical_cols and numeric_cols and n_rows <= 12:
        return {
            "chart_type": "pie",
            "labels": categorical_cols[0],
            "values": numeric_cols[0],
            "title": f"Distribution of {numeric_cols[0]}",
        }

    # Two numeric columns → scatter
    if len(numeric_cols) >= 2:
        return {
            "chart_type": "scatter",
            "x": numeric_cols[0],
            "y": numeric_cols[1],
            "title": f"{numeric_cols[1]} vs {numeric_cols[0]}",
        }

    return None
