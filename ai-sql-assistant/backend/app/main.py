"""
FastAPI Application Entry Point
-------------------------------
AI Powered SQL Assistant — backend API.

Run locally:  uvicorn app.main:app --reload --port 8000
Run in Docker: see docker-compose.yml
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes import query


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks — log config for debugging."""
    settings = get_settings()
    print(f"[startup] LLM provider: {settings.llm_provider}")
    print(f"[startup] Database: {settings.database_path}")
    yield
    print("[shutdown] Backend stopped.")


app = FastAPI(
    title="AI SQL Assistant API",
    description="Natural language to SQL — educational demo backend",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow Streamlit frontend to call the API from Docker network
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(query.router, prefix="/api", tags=["query"])


@app.get("/")
async def root():
    return {
        "message": "AI SQL Assistant API",
        "docs": "/docs",
        "health": "/api/health",
    }
