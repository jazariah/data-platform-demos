import uuid
from datetime import datetime

from models import EventType, HealthcareEvent, PatientState


def generate_fhir_patient(patient: PatientState, hospital_id: str) -> HealthcareEvent:
    now = datetime.utcnow()
    resource = {
        "resourceType": "Patient",
        "id": patient.patient_id,
        "meta": {
            "lastUpdated": now.isoformat() + "Z",
            "source": hospital_id,
        },
        "identifier": [
            {
                "system": f"urn:oid:{hospital_id}:mrn",
                "value": patient.mrn,
            }
        ],
        "name": [
            {
                "family": patient.last_name,
                "given": [patient.first_name],
            }
        ],
        "gender": {"M": "male", "F": "female", "O": "other"}.get(patient.gender, "unknown"),
        "birthDate": patient.date_of_birth,
        "extension": [
            {
                "url": "http://hospital.local/StructureDefinition/encounter",
                "valueReference": {"reference": f"Encounter/{patient.encounter_id}"},
            },
            {
                "url": "http://hospital.local/StructureDefinition/unit",
                "valueString": patient.unit_name,
            },
            {
                "url": "http://hospital.local/StructureDefinition/bed",
                "valueString": patient.bed,
            },
        ],
    }

    return HealthcareEvent(
        event_id=str(uuid.uuid4()),
        event_type=EventType.FHIR_PATIENT,
        timestamp=now,
        hospital_id=hospital_id,
        patient_id=patient.patient_id,
        encounter_id=patient.encounter_id,
        payload=resource,
    )
