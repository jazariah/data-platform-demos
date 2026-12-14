import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from pydantic import BaseModel

from stream_engine import StreamEngine

engine = StreamEngine()
_stream_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _stream_task
    engine.start()

    async def loop():
        interval_ms = engine.config["streaming"]["interval_ms"]
        while engine._running:
            events = engine.generate_batch()
            await engine._forward_to_nifi(events)
            await asyncio.sleep(interval_ms / 1000.0)

    _stream_task = asyncio.create_task(loop())
    yield
    engine.stop()
    if _stream_task:
        _stream_task.cancel()
        try:
            await _stream_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Healthcare Synthetic Event Generator",
    description="Continuous synthetic HL7, FHIR, vitals, medication, and alert streams",
    version="1.0.0",
    lifespan=lifespan,
)


class StatsResponse(BaseModel):
    patient_count: int
    total_events: int
    events_by_type: dict
    started_at: str | None
    last_event_at: str | None


@app.get("/health")
def health():
    return {"status": "ok", "streaming": engine._running}


@app.get("/stats", response_model=StatsResponse)
def stats():
    return StatsResponse(
        patient_count=engine.pool.count,
        total_events=engine.stats["total_events"],
        events_by_type=engine.stats["events_by_type"],
        started_at=engine.stats["started_at"],
        last_event_at=engine.stats["last_event_at"],
    )


@app.get("/patients")
def list_patients(limit: int = Query(50, le=500)):
    patients = engine.pool.list_patients()[:limit]
    return [p.model_dump(mode="json") for p in patients]


@app.get("/events/recent")
def recent_events(
    limit: int = Query(100, le=1000),
    event_type: str | None = None,
):
    return engine.get_recent(limit=limit, event_type=event_type)


@app.post("/events/batch")
def generate_batch(size: int = Query(25, le=200)):
    events = engine.generate_batch(size=size)
    return [e.model_dump(mode="json") for e in events]


@app.get("/events/sample/{event_type}")
def sample_event(event_type: str):
    patient = engine.pool.random_patient()
    from models import EventType

    try:
        et = EventType(event_type)
    except ValueError:
        return {"error": f"Unknown event type. Use: {[t.value for t in EventType]}"}

    from stream_engine import EVENT_GENERATORS

    gen = EVENT_GENERATORS[et]
    event = gen(engine.pool, engine.config, patient)
    return event.model_dump(mode="json")
