"""
app/routers/health.py — Simple health check endpoint
"""
from fastapi import APIRouter
from app.database import engine
from sqlalchemy import text

router = APIRouter()


@router.get("")
async def health_check():
    """Liveness probe."""
    return {"status": "ok"}


@router.get("/db")
async def db_health():
    """Check database connectivity."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ok", "db": "connected"}
    except Exception as e:
        return {"status": "error", "db": str(e)}
