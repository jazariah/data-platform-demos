from fastapi import APIRouter, Query

from app.services import analytics
from app.services.iceberg_query import query_table

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("/active")
async def active_alerts(
    severity: str | None = None,
    limit: int = Query(100, le=500),
):
    rows = query_table("clinical_alerts", limit=limit * 2)
    if not rows:
        events = await analytics.fetch_live_events(limit=limit * 2)
        rows = [
            {
                **e.get("payload", {}),
                "patient_id": e.get("patient_id"),
                "event_timestamp": e.get("timestamp"),
            }
            for e in events
            if e.get("event_type") == "alert"
        ]
    rows = [r for r in rows if not r.get("acknowledged")]
    if severity:
        rows = [r for r in rows if r.get("severity") == severity]
    rows.sort(key=lambda x: x.get("escalation_level", 0), reverse=True)
    return rows[:limit]
