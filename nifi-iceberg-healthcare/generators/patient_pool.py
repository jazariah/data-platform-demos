import random
import uuid
from datetime import datetime, timedelta

from faker import Faker

from models import PatientState

fake = Faker()


class PatientPool:
    def __init__(self, config: dict):
        self.config = config
        self.patients: dict[str, PatientState] = {}
        self._init_pool()

    def _init_pool(self) -> None:
        count = self.config["patients"]["count"]
        units = self.config["units"]
        now = datetime.utcnow()

        for _ in range(count):
            unit = random.choice(units)
            admission = now - timedelta(hours=random.randint(1, 168))
            patient_id = str(uuid.uuid4())
            first = fake.first_name()
            last = fake.last_name()
            bed_num = random.randint(1, unit["beds"])

            self.patients[patient_id] = PatientState(
                patient_id=patient_id,
                mrn=f"MRN{fake.numerify('########')}",
                first_name=first,
                last_name=last,
                date_of_birth=fake.date_of_birth(minimum_age=18, maximum_age=95).isoformat(),
                gender=random.choice(["M", "F", "O"]),
                unit_id=unit["id"],
                unit_name=unit["name"],
                bed=f"{unit['id']}-{bed_num:02d}",
                attending_physician=f"Dr. {fake.last_name()}",
                admission_time=admission,
                encounter_id=str(uuid.uuid4()),
                status=random.choices(
                    ["admitted", "observation", "discharge_pending"],
                    weights=[0.75, 0.15, 0.10],
                )[0],
                acuity=random.choices([1, 2, 3, 4, 5], weights=[0.1, 0.2, 0.4, 0.2, 0.1])[0],
            )

    def random_patient(self) -> PatientState:
        return random.choice(list(self.patients.values()))

    def get(self, patient_id: str) -> PatientState | None:
        return self.patients.get(patient_id)

    def transfer_unit(self, patient: PatientState) -> PatientState:
        unit = random.choice(self.config["units"])
        bed_num = random.randint(1, unit["beds"])
        patient.unit_id = unit["id"]
        patient.unit_name = unit["name"]
        patient.bed = f"{unit['id']}-{bed_num:02d}"
        return patient

    def discharge(self, patient_id: str) -> None:
        if patient_id in self.patients:
            del self.patients[patient_id]

    def admit_new(self) -> PatientState:
        units = self.config["units"]
        unit = random.choice(units)
        now = datetime.utcnow()
        patient_id = str(uuid.uuid4())
        first = fake.first_name()
        last = fake.last_name()
        bed_num = random.randint(1, unit["beds"])

        patient = PatientState(
            patient_id=patient_id,
            mrn=f"MRN{fake.numerify('########')}",
            first_name=first,
            last_name=last,
            date_of_birth=fake.date_of_birth(minimum_age=18, maximum_age=95).isoformat(),
            gender=random.choice(["M", "F", "O"]),
            unit_id=unit["id"],
            unit_name=unit["name"],
            bed=f"{unit['id']}-{bed_num:02d}",
            attending_physician=f"Dr. {fake.last_name()}",
            admission_time=now,
            encounter_id=str(uuid.uuid4()),
            status="admitted",
            acuity=random.randint(1, 5),
        )
        self.patients[patient_id] = patient
        return patient

    @property
    def count(self) -> int:
        return len(self.patients)

    def list_patients(self) -> list[PatientState]:
        return list(self.patients.values())
