import asyncio
import os
import random
import uuid
from collections import deque
from datetime import datetime

import httpx

from config_loader import load_config
from events import (
    generate_alert,
    generate_fhir_patient,
    generate_hl7_adt,
    generate_medication,
    generate_vitals,
)
from models import EventType, HealthcareEvent
from patient_pool import PatientPool

EVENT_GENERATORS = {
    EventType.HL7_ADT: lambda pool, cfg, patient: generate_hl7_adt(
        patient, cfg["hospital"]["id"], random.choice(["A01", "A02", "A03", "A08"])
    ),
    EventType.FHIR_PATIENT: lambda pool, cfg, patient: generate_fhir_patient(
        patient, cfg["hospital"]["id"]
    ),
    EventType.VITALS: lambda pool, cfg, patient: generate_vitals(
        patient, cfg["hospital"]["id"], cfg
    ),
    EventType.MEDICATION: lambda pool, cfg, patient: generate_medication(
        patient, cfg["hospital"]["id"], cfg
    ),
    EventType.ALERT: lambda pool, cfg, patient: generate_alert(
        patient, cfg["hospital"]["id"], cfg
    ),
}


class StreamEngine:
    def __init__(self):
        self.config = load_config()
        self.pool = PatientPool(self.config)
        self.recent_events: deque[HealthcareEvent] = deque(maxlen=5000)
        self.stats = {
            "total_events": 0,
            "events_by_type": {t.value: 0 for t in EventType},
            "started_at": None,
            "last_event_at": None,
        }
        self._running = False
        self._task: asyncio.Task | None = None
        self.nifi_url = os.environ.get("NIFI_INGEST_URL", "")

    def _weighted_event_type(self) -> EventType:
        weights = self.config["streaming"]["event_weights"]
        types = list(EventType)
        probs = [weights.get(t.value, 0.2) for t in types]
        return random.choices(types, weights=probs)[0]

    def generate_batch(self, size: int | None = None) -> list[HealthcareEvent]:
        batch_size = size or self.config["streaming"]["batch_size"]
        events = []

        for _ in range(batch_size):
            if random.random() < 0.02 and self.pool.count < self.config["patients"]["max_count"]:
                patient = self.pool.admit_new()
                events.append(generate_hl7_adt(patient, self.config["hospital"]["id"], "A01"))
                continue

            if random.random() < 0.01 and self.pool.count > self.config["patients"]["min_count"]:
                patient = self.pool.random_patient()
                self.pool.discharge(patient.patient_id)
                events.append(generate_hl7_adt(patient, self.config["hospital"]["id"], "A03"))
                continue

            patient = self.pool.random_patient()
            if random.random() < 0.03:
                self.pool.transfer_unit(patient)
                events.append(generate_hl7_adt(patient, self.config["hospital"]["id"], "A02"))

            event_type = self._weighted_event_type()
            gen = EVENT_GENERATORS[event_type]
            event = gen(self.pool, self.config, patient)
            events.append(event)

        for e in events:
            self.recent_events.append(e)
            self.stats["total_events"] += 1
            self.stats["events_by_type"][e.event_type.value] += 1
            self.stats["last_event_at"] = e.timestamp.isoformat()

        return events

    async def _forward_to_nifi(self, events: list[HealthcareEvent]) -> None:
        if not self.nifi_url:
            return
        async with httpx.AsyncClient(timeout=5.0) as client:
            for event in events:
                try:
                    body = event.model_dump(mode="json")
                    await client.post(self.nifi_url, json=body)
                except Exception:
                    pass

    async def _stream_loop(self) -> None:
        interval_ms = int(
            os.environ.get("STREAM_INTERVAL_MS", self.config["streaming"]["interval_ms"])
        )
        self.stats["started_at"] = datetime.utcnow().isoformat()

        while self._running:
            events = self.generate_batch()
            await self._forward_to_nifi(events)
            await asyncio.sleep(interval_ms / 1000.0)

    def start(self) -> None:
        if not self._running:
            self._running = True

    def stop(self) -> None:
        self._running = False

    async def run_background(self) -> None:
        self.start()
        while self._running:
            await self._stream_loop()

    def get_recent(self, limit: int = 100, event_type: str | None = None) -> list[dict]:
        items = list(self.recent_events)
        if event_type:
            items = [e for e in items if e.event_type.value == event_type]
        return [e.model_dump(mode="json") for e in items[-limit:]][::-1]
