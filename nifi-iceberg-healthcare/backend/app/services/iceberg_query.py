from datetime import datetime
from typing import Any

import pandas as pd
import pyarrow as pa
from pyiceberg.table import Table

from app.catalog import get_catalog, table_id


def _table_to_df(table: Table, snapshot_id: int | None = None, limit: int = 1000) -> pd.DataFrame:
    if snapshot_id is not None:
        scan = table.scan(snapshot_id=snapshot_id)
    else:
        scan = table.scan()
    arrow = scan.to_arrow()
    if arrow.num_rows == 0:
        return pd.DataFrame()
    df = arrow.to_pandas()
    if limit and len(df) > limit:
        df = df.tail(limit)
    return df


def query_table(
    name: str,
    snapshot_id: int | None = None,
    limit: int = 1000,
) -> list[dict[str, Any]]:
    catalog = get_catalog()
    try:
        table = catalog.load_table(table_id(name))
    except Exception:
        return []
    df = _table_to_df(table, snapshot_id=snapshot_id, limit=limit)
    if df.empty:
        return []
    for col in df.select_dtypes(include=["datetime64", "datetimetz"]).columns:
        df[col] = df[col].astype(str)
    return df.to_dict(orient="records")


def list_snapshots(name: str) -> list[dict[str, Any]]:
    catalog = get_catalog()
    try:
        table = catalog.load_table(table_id(name))
    except Exception:
        return []
    snapshots = []
    for snap in table.metadata.snapshots:
        snapshots.append(
            {
                "snapshot_id": snap.snapshot_id,
                "timestamp_ms": snap.timestamp_ms,
                "timestamp": datetime.utcfromtimestamp(snap.timestamp_ms / 1000).isoformat()
                if snap.timestamp_ms
                else None,
            }
        )
    return sorted(snapshots, key=lambda x: x["snapshot_id"], reverse=True)


def table_schema_info(name: str) -> dict:
    catalog = get_catalog()
    try:
        table = catalog.load_table(table_id(name))
    except Exception as e:
        return {"error": str(e)}
    schema = table.schema()
    fields = [
        {"id": f.field_id, "name": f.name, "type": str(f.field_type), "required": f.required}
        for f in schema.fields
    ]
    return {
        "table": table_id(name),
        "fields": fields,
        "snapshot_count": len(table.metadata.snapshots),
        "current_snapshot_id": table.metadata.current_snapshot_id,
    }
