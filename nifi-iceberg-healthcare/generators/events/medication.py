import random
import uuid
from datetime import datetime

from models import EventType, HealthcareEvent, PatientState


def generate_medication(patient: PatientState, hospital_id: str, config: dict) -> HealthcareEvent:
    now = datetime.utcnow()
    med = random.choice(config["medications"]["common"])
    order_id = str(uuid.uuid4())
    action = random.choices(
        ["ordered", "administered", "held", "discontinued"],
        weights=[0.25, 0.55, 0.10, 0.10],
    )[0]

    payload = {
        "order_id": order_id,
        "medication_name": med["name"],
        "route": med["route"],
        "dose": med["dose"],
        "action": action,
        "ordered_by": patient.attending_physician,
        "unit_id": patient.unit_id,
        "bed": patient.bed,
        "pharmacy_verified": random.random() > 0.05,
        "interaction_check_passed": random.random() > 0.03,
    }

    return HealthcareEvent(
        event_id=str(uuid.uuid4()),
        event_type=EventType.MEDICATION,
        timestamp=now,
        hospital_id=hospital_id,
        patient_id=patient.patient_id,
        encounter_id=patient.encounter_id,
        payload=payload,
    )
