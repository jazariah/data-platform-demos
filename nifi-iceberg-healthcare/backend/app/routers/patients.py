from fastapi import APIRouter, Query

from app.services import analytics
from app.services.iceberg_query import query_table

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.get("")
async def list_patients(limit: int = Query(100, le=500)):
    return await analytics.fetch_live_patients()


@router.get("/{patient_id}/vitals")
async def patient_vitals(patient_id: str, limit: int = Query(50, le=500)):
    rows = query_table("patient_vitals", limit=500)
    filtered = [r for r in rows if r.get("patient_id") == patient_id][-limit:]
    if not filtered:
        events = await analytics.fetch_live_events(limit=500)
        filtered = [
            e["payload"]
            for e in events
            if e.get("patient_id") == patient_id and e.get("event_type") == "vitals"
        ][-limit:]
    return filtered


@router.get("/{patient_id}/timeline")
async def patient_timeline(patient_id: str):
    events = await analytics.fetch_live_events(limit=500)
    iceberg = {
        "encounters": [r for r in query_table("patient_encounters", limit=200) if r.get("patient_id") == patient_id],
        "vitals": [r for r in query_table("patient_vitals", limit=200) if r.get("patient_id") == patient_id],
        "medications": [r for r in query_table("medication_orders", limit=200) if r.get("patient_id") == patient_id],
        "alerts": [r for r in query_table("clinical_alerts", limit=200) if r.get("patient_id") == patient_id],
    }
    return analytics.patient_timeline(patient_id, events, iceberg)
