from fastapi import APIRouter

from app.services import analytics
from app.services.iceberg_query import query_table

router = APIRouter(prefix="/api/operations", tags=["operations"])


@router.get("/overview")
async def overview():
    patients = await analytics.fetch_live_patients()
    stats = await analytics.fetch_generator_stats()
    alerts = query_table("clinical_alerts", limit=500)
    if not alerts:
        events = await analytics.fetch_live_events(limit=300)
        alerts = [
            e["payload"]
            for e in events
            if e.get("event_type") == "alert"
        ]
    return analytics.operations_overview(patients, stats, alerts)


@router.get("/bed-occupancy")
async def bed_occupancy():
    patients = await analytics.fetch_live_patients()
    return analytics.bed_occupancy(patients)
