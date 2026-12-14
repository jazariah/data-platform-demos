"""Poll generator and write events to Iceberg tables (demo path alongside NiFi)."""
from datetime import datetime, timezone

import httpx
import pyarrow as pa

from app.catalog import get_catalog, table_id
from app.config import settings


def _ts_col():
    return pa.timestamp("us", tz="UTC")


def _append_safe(table_name: str, arrow_table: pa.Table) -> int:
    try:
        catalog = get_catalog()
        table = catalog.load_table(table_id(table_name))
        table.append(arrow_table)
        return arrow_table.num_rows
    except Exception:
        return 0


def map_event_to_tables(event: dict) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    pa_ts = _ts_col()
    event_type = event.get("event_type", "")
    payload = event.get("payload", {})
    ts = event.get("timestamp", now.isoformat())
    if isinstance(ts, str):
        try:
            event_ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            event_ts = now
    else:
        event_ts = now

    written = {}

    if event_type == "hl7_adt":
        t = pa.table(
            {
                "encounter_id": [event.get("encounter_id", "")],
                "patient_id": [event.get("patient_id", "")],
                "mrn": [payload.get("mrn")],
                "event_id": [event.get("event_id", "")],
                "event_type": [event_type],
                "message_type": [payload.get("message_type")],
                "unit_id": [payload.get("unit_id")],
                "unit_name": [payload.get("unit_name")],
                "bed": [payload.get("bed")],
                "status": [payload.get("status")],
                "attending": [payload.get("attending")],
                "acuity": [payload.get("acuity")],
                "hospital_id": [event.get("hospital_id")],
                "event_timestamp": pa.array([event_ts], type=pa_ts),
                "ingested_at": pa.array([now], type=pa_ts),
            }
        )
        written["patient_encounters"] = _append_safe("patient_encounters", t)

    elif event_type == "vitals":
        t = pa.table(
            {
                "event_id": [event.get("event_id", "")],
                "patient_id": [event.get("patient_id", "")],
                "encounter_id": [event.get("encounter_id", "")],
                "heart_rate_bpm": [payload.get("heart_rate_bpm")],
                "spo2_pct": [payload.get("spo2_pct")],
                "systolic_bp": [payload.get("systolic_bp")],
                "diastolic_bp": [payload.get("diastolic_bp")],
                "temperature_f": [payload.get("temperature_f")],
                "respiratory_rate": [payload.get("respiratory_rate")],
                "unit_id": [payload.get("unit_id")],
                "bed": [payload.get("bed")],
                "is_critical": [payload.get("is_critical", False)],
                "device_id": [payload.get("device_id")],
                "event_timestamp": pa.array([event_ts], type=pa_ts),
                "ingested_at": pa.array([now], type=pa_ts),
            }
        )
        written["patient_vitals"] = _append_safe("patient_vitals", t)

    elif event_type == "medication":
        t = pa.table(
            {
                "order_id": [payload.get("order_id", event.get("event_id"))],
                "patient_id": [event.get("patient_id", "")],
                "encounter_id": [event.get("encounter_id", "")],
                "event_id": [event.get("event_id", "")],
                "medication_name": [payload.get("medication_name")],
                "route": [payload.get("route")],
                "dose": [payload.get("dose")],
                "action": [payload.get("action")],
                "ordered_by": [payload.get("ordered_by")],
                "pharmacy_verified": [payload.get("pharmacy_verified")],
                "interaction_check_passed": [payload.get("interaction_check_passed")],
                "unit_id": [payload.get("unit_id")],
                "event_timestamp": pa.array([event_ts], type=pa_ts),
                "ingested_at": pa.array([now], type=pa_ts),
            }
        )
        written["medication_orders"] = _append_safe("medication_orders", t)

    elif event_type == "alert":
        t = pa.table(
            {
                "alert_id": [payload.get("alert_id", event.get("event_id"))],
                "patient_id": [event.get("patient_id", "")],
                "encounter_id": [event.get("encounter_id", "")],
                "event_id": [event.get("event_id", "")],
                "alert_type": [payload.get("alert_type")],
                "severity": [payload.get("severity")],
                "message": [payload.get("message")],
                "unit_id": [payload.get("unit_id")],
                "bed": [payload.get("bed")],
                "acknowledged": [payload.get("acknowledged", False)],
                "escalation_level": [payload.get("escalation_level", 0)],
                "assigned_to": [payload.get("assigned_to")],
                "event_timestamp": pa.array([event_ts], type=pa_ts),
                "ingested_at": pa.array([now], type=pa_ts),
            }
        )
        written["clinical_alerts"] = _append_safe("clinical_alerts", t)

    return written


async def poll_and_ingest() -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(
            f"{settings.generator_url}/events/batch",
            params={"size": settings.ingest_batch_size},
        )
        events = r.json()

    totals: dict[str, int] = {}
    for event in events:
        written = map_event_to_tables(event)
        for k, v in written.items():
            totals[k] = totals.get(k, 0) + v

    return {"ingested_events": len(events), "rows_written": totals}
