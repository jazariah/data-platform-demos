"""Operational analytics — combines Iceberg data with live generator feed."""
from collections import defaultdict
from typing import Any

import httpx

from app.config import settings
from app.services.iceberg_query import query_table


async def fetch_live_patients() -> list[dict]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(f"{settings.generator_url}/patients", params={"limit": 500})
        return r.json()


async def fetch_live_events(limit: int = 200) -> list[dict]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{settings.generator_url}/events/recent",
            params={"limit": limit},
        )
        return r.json()


async def fetch_generator_stats() -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(f"{settings.generator_url}/stats")
        return r.json()


def bed_occupancy(patients: list[dict], units_config: list[dict] | None = None) -> list[dict]:
    units = units_config or [
        {"id": "ER", "name": "Emergency Department", "beds": 32},
        {"id": "ICU", "name": "Intensive Care Unit", "beds": 24},
        {"id": "MS", "name": "Medical-Surgical", "beds": 64},
        {"id": "CARD", "name": "Cardiology", "beds": 28},
        {"id": "ONC", "name": "Oncology", "beds": 20},
    ]
    occupied = defaultdict(int)
    for p in patients:
        occupied[p.get("unit_id", "UNKNOWN")] += 1

    result = []
    for u in units:
        occ = occupied.get(u["id"], 0)
        capacity = u["beds"]
        result.append(
            {
                "unit_id": u["id"],
                "unit_name": u["name"],
                "capacity": capacity,
                "occupied": occ,
                "available": max(0, capacity - occ),
                "occupancy_pct": round(100 * occ / capacity, 1) if capacity else 0,
            }
        )
    return result


def operations_overview(patients: list[dict], stats: dict, alerts: list[dict]) -> dict[str, Any]:
    critical_alerts = [a for a in alerts if a.get("severity") == "critical"]
    warning_alerts = [a for a in alerts if a.get("severity") == "warning"]
    acuity_dist = defaultdict(int)
    for p in patients:
        acuity_dist[p.get("acuity", 3)] += 1

    return {
        "active_patients": len(patients),
        "total_events": stats.get("total_events", 0),
        "events_by_type": stats.get("events_by_type", {}),
        "critical_alerts": len(critical_alerts),
        "warning_alerts": len(warning_alerts),
        "acuity_distribution": dict(acuity_dist),
        "units_with_patients": len({p.get("unit_id") for p in patients}),
    }


def patient_timeline(patient_id: str, events: list[dict], iceberg_rows: dict) -> list[dict]:
    timeline = []
    for e in events:
        if e.get("patient_id") != patient_id:
            continue
        timeline.append(
            {
                "timestamp": e.get("timestamp"),
                "type": e.get("event_type"),
                "summary": _event_summary(e),
                "source": "stream",
            }
        )
    for table_name, rows in iceberg_rows.items():
        for row in rows:
            pid = row.get("patient_id")
            if pid != patient_id:
                continue
            ts = row.get("event_timestamp") or row.get("updated_at")
            timeline.append(
                {
                    "timestamp": str(ts),
                    "type": table_name,
                    "summary": str(row)[:200],
                    "source": "iceberg",
                }
            )
    timeline.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
    return timeline[:100]


def _event_summary(event: dict) -> str:
    et = event.get("event_type", "")
    p = event.get("payload", {})
    if et == "vitals":
        return f"HR {p.get('heart_rate_bpm')} SpO2 {p.get('spo2_pct')}%"
    if et == "alert":
        return p.get("message", "Alert")
    if et == "medication":
        return f"{p.get('action')} {p.get('medication_name')}"
    if et == "hl7_adt":
        return p.get("message_type", "ADT")
    return et
