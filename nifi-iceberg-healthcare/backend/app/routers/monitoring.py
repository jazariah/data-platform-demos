from fastapi import APIRouter, Query

from app.services import analytics
from app.services.iceberg_query import query_table

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


@router.get("/vitals/recent")
async def recent_vitals(
    unit_id: str | None = None,
    critical_only: bool = False,
    limit: int = Query(100, le=500),
):
    rows = query_table("patient_vitals", limit=limit * 3)
    if not rows:
        events = await analytics.fetch_live_events(limit=limit * 3)
        rows = [
            {
                **e.get("payload", {}),
                "patient_id": e.get("patient_id"),
                "encounter_id": e.get("encounter_id"),
                "event_timestamp": e.get("timestamp"),
            }
            for e in events
            if e.get("event_type") == "vitals"
        ]
    if unit_id:
        rows = [r for r in rows if r.get("unit_id") == unit_id]
    if critical_only:
        rows = [r for r in rows if r.get("is_critical")]
    return rows[-limit:][::-1]


@router.get("/stream/events")
async def stream_events(
    event_type: str | None = None,
    limit: int = Query(100, le=1000),
):
    events = await analytics.fetch_live_events(limit=limit * 3 if event_type else limit)
    if event_type:
        events = [e for e in events if e.get("event_type") == event_type]
    return events[:limit]
