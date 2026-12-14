import random
import uuid
from datetime import datetime

from models import EventType, HealthcareEvent, PatientState


def _maybe_anomaly(value: float, low: float, high: float, rate: float) -> float:
    if random.random() < rate:
        return round(random.choice([low - random.uniform(5, 20), high + random.uniform(5, 25)]), 1)
    return round(random.uniform(low, high), 1)


def generate_vitals(patient: PatientState, hospital_id: str, config: dict) -> HealthcareEvent:
    now = datetime.utcnow()
    ranges = config["vitals"]["normal_ranges"]
    anomaly_rate = config["vitals"]["anomaly_rate"]

    vitals = {
        "heart_rate_bpm": int(_maybe_anomaly(80, *ranges["heart_rate"], anomaly_rate)),
        "spo2_pct": _maybe_anomaly(98, *ranges["spo2"], anomaly_rate),
        "systolic_bp": int(_maybe_anomaly(120, *ranges["systolic_bp"], anomaly_rate)),
        "diastolic_bp": int(_maybe_anomaly(80, *ranges["diastolic_bp"], anomaly_rate)),
        "temperature_f": _maybe_anomaly(98.4, *ranges["temperature_f"], anomaly_rate),
        "respiratory_rate": int(_maybe_anomaly(16, *ranges["respiratory_rate"], anomaly_rate)),
        "device_id": f"MON-{patient.unit_id}-{patient.bed}",
    }

    is_critical = (
        vitals["heart_rate_bpm"] < 50
        or vitals["heart_rate_bpm"] > 130
        or vitals["spo2_pct"] < 90
        or vitals["systolic_bp"] > 180
        or vitals["temperature_f"] > 103
    )

    payload = {
        **vitals,
        "unit_id": patient.unit_id,
        "bed": patient.bed,
        "is_critical": is_critical,
        "monitoring_source": "bedside_telemetry",
    }

    return HealthcareEvent(
        event_id=str(uuid.uuid4()),
        event_type=EventType.VITALS,
        timestamp=now,
        hospital_id=hospital_id,
        patient_id=patient.patient_id,
        encounter_id=patient.encounter_id,
        payload=payload,
    )
