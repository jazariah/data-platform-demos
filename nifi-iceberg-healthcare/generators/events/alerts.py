import random
import uuid
from datetime import datetime

from models import EventType, HealthcareEvent, PatientState


def generate_alert(patient: PatientState, hospital_id: str, config: dict) -> HealthcareEvent:
    now = datetime.utcnow()
    alert_type = random.choice(config["alerts"]["types"])
    severity = random.choices(
        config["alerts"]["severities"],
        weights=[0.4, 0.4, 0.2],
    )[0]

    messages = {
        "vitals_threshold": f"Vitals outside normal range for {patient.bed}",
        "medication_interaction": f"Potential drug interaction flagged for {patient.mrn}",
        "fall_risk": f"Elevated fall risk score - {patient.unit_name}",
        "sepsis_screen": f"Sepsis screening positive - immediate review required",
        "code_blue": f"Code Blue activated - {patient.unit_name} {patient.bed}",
        "bed_exit": f"Unassisted bed exit detected - {patient.bed}",
    }

    payload = {
        "alert_id": str(uuid.uuid4()),
        "alert_type": alert_type,
        "severity": severity,
        "message": messages.get(alert_type, "Clinical alert"),
        "unit_id": patient.unit_id,
        "bed": patient.bed,
        "acknowledged": False,
        "escalation_level": {"info": 0, "warning": 1, "critical": 2}[severity],
        "assigned_to": f"RN {patient.unit_id}-Pool",
    }

    return HealthcareEvent(
        event_id=str(uuid.uuid4()),
        event_type=EventType.ALERT,
        timestamp=now,
        hospital_id=hospital_id,
        patient_id=patient.patient_id,
        encounter_id=patient.encounter_id,
        payload=payload,
    )
