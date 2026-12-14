from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, Enum):
    HL7_ADT = "hl7_adt"
    FHIR_PATIENT = "fhir_patient"
    VITALS = "vitals"
    MEDICATION = "medication"
    ALERT = "alert"


class PatientState(BaseModel):
    patient_id: str
    mrn: str
    first_name: str
    last_name: str
    date_of_birth: str
    gender: str
    unit_id: str
    unit_name: str
    bed: str
    attending_physician: str
    admission_time: datetime
    encounter_id: str
    status: str = "admitted"
    acuity: int = Field(ge=1, le=5, default=3)


class HealthcareEvent(BaseModel):
    event_id: str
    event_type: EventType
    timestamp: datetime
    hospital_id: str
    patient_id: str
    encounter_id: str
    payload: dict[str, Any]
    raw_hl7: str | None = None
