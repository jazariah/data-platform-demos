from fastapi import APIRouter, Query

from app.services.iceberg_query import list_snapshots, query_table, table_schema_info

router = APIRouter(prefix="/api/iceberg", tags=["iceberg"])

TABLES = [
    "patient_encounters",
    "patient_vitals",
    "medication_orders",
    "clinical_alerts",
    "patient_summary",
]


@router.get("/tables")
def list_tables():
    return [{"name": t, "full_name": f"healthcare.{t}"} for t in TABLES]


@router.get("/tables/{table_name}/schema")
def schema(table_name: str):
    return table_schema_info(table_name)


@router.get("/tables/{table_name}/data")
def table_data(
    table_name: str,
    limit: int = Query(100, le=5000),
):
    return query_table(table_name, limit=limit)


@router.get("/tables/{table_name}/snapshots")
def snapshots(table_name: str):
    return list_snapshots(table_name)


@router.get("/time-travel")
def time_travel(
    table_name: str = Query(..., description="Iceberg table name"),
    snapshot_id: int = Query(..., description="Snapshot ID to read"),
    limit: int = Query(100, le=5000),
):
    return {
        "table": table_name,
        "snapshot_id": snapshot_id,
        "rows": query_table(table_name, snapshot_id=snapshot_id, limit=limit),
    }
