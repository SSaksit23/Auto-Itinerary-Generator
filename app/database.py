"""
app/database.py — Async SQLAlchemy engine, session factory, and base model
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, TIMESTAMP, text
from app.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.effective_database_url,   # built from DB_HOST/DB_PORT — Docker Compose overrides work
    echo=(settings.app_env == "development"),
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    """FastAPI dependency — yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
