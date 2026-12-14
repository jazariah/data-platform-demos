import uuid
from datetime import datetime

from models import EventType, HealthcareEvent, PatientState


def _hl7_timestamp(dt: datetime) -> str:
    return dt.strftime("%Y%m%d%H%M%S")


def generate_hl7_adt(
    patient: PatientState,
    hospital_id: str,
    message_type: str = "A01",
) -> HealthcareEvent:
    """Generate HL7 v2.5 ADT message (admit, transfer, discharge)."""
    now = datetime.utcnow()
    ts = _hl7_timestamp(now)

    segments = [
        f"MSH|^~\\&|EPIC|{hospital_id}|NIFI|INGEST|{ts}||ADT^{message_type}|{uuid.uuid4().hex[:12]}|P|2.5",
        f"EVN|{message_type}|{ts}",
        f"PID|1||{patient.mrn}^^^MR||{patient.last_name}^{patient.first_name}||{patient.date_of_birth.replace('-', '')}|{patient.gender}",
        f"PV1|1|I|{patient.unit_id}^{patient.bed}^^^{patient.unit_name}||||{patient.attending_physician}|||||||||{patient.encounter_id}",
        f"PV2|||{patient.status}|||||||||||||||||||{patient.acuity}",
    ]
    raw_hl7 = "\r".join(segments)

    payload = {
        "message_type": f"ADT^{message_type}",
        "mrn": patient.mrn,
        "patient_name": f"{patient.last_name}, {patient.first_name}",
        "unit_id": patient.unit_id,
        "unit_name": patient.unit_name,
        "bed": patient.bed,
        "encounter_id": patient.encounter_id,
        "attending": patient.attending_physician,
        "status": patient.status,
        "acuity": patient.acuity,
    }

    return HealthcareEvent(
        event_id=str(uuid.uuid4()),
        event_type=EventType.HL7_ADT,
        timestamp=now,
        hospital_id=hospital_id,
        patient_id=patient.patient_id,
        encounter_id=patient.encounter_id,
        payload=payload,
        raw_hl7=raw_hl7,
    )
