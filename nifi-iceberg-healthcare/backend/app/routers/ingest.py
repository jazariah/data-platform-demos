from fastapi import APIRouter

from app.services.ingest import map_event_to_tables, poll_and_ingest

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/poll")
async def ingest_poll():
    return await poll_and_ingest()


@router.post("/event")
async def ingest_single(event: dict):
    return map_event_to_tables(event)
