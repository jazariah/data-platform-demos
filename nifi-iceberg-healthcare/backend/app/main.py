import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import alerts, iceberg, ingest, monitoring, operations, patients
from app.services.ingest import poll_and_ingest

_ingest_task: asyncio.Task | None = None


async def _background_ingest():
    while True:
        try:
            await poll_and_ingest()
        except Exception:
            pass
        await asyncio.sleep(settings.ingest_poll_interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _ingest_task
    if settings.ingest_enabled:
        _ingest_task = asyncio.create_task(_background_ingest())
    yield
    if _ingest_task:
        _ingest_task.cancel()
        try:
            await _ingest_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Healthcare Interoperability API",
    description="FastAPI backend for NiFi + Iceberg hospital demo",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(operations.router)
app.include_router(patients.router)
app.include_router(alerts.router)
app.include_router(monitoring.router)
app.include_router(iceberg.router)
app.include_router(ingest.router)


@app.get("/health")
def health():
    return {"status": "ok", "catalog": settings.catalog_name}
