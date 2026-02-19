"""
app/main.py — FastAPI application entrypoint
"""
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import engine, Base
from app.routers import webhook, trips, health, openclaw

settings = get_settings()
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info("Starting Itin Creator API", env=settings.app_env)
    # Create tables if not exist (migrations handled by SQL init scripts)
    # async with engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)
    yield
    logger.info("Shutting down Itin Creator API")
    await engine.dispose()


app = FastAPI(
    title="Intelligent Travel Itinerary Generation System",
    description="Multi-agent AI system that generates Thai-language travel itineraries from quotation documents.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────────
app.include_router(health.router,    prefix="/health",    tags=["health"])
app.include_router(webhook.router,   prefix="/webhook",   tags=["line-webhook"])
app.include_router(trips.router,     prefix="/trips",     tags=["trips"])
app.include_router(openclaw.router,  prefix="/openclaw",  tags=["openclaw"])
