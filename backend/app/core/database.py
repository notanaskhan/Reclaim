from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from backend.app.core.config import get_settings

settings = get_settings()

# ── Long-lived engine for the FastAPI process ────────────────────────────────
# FastAPI keeps a single event loop for its lifetime, so connection pooling is
# safe and beneficial here.
engine = create_async_engine(
    settings.async_database_url,
    echo=settings.is_development,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ── Per-task session for Celery workers ──────────────────────────────────────
# Celery's prefork pool runs each task in a fresh asyncio event loop via
# asyncio.run(). asyncpg connections are bound to the loop they were created
# on, so a process-wide engine breaks ("Future attached to a different loop").
# Tasks must build a fresh engine inside their own loop and dispose it on exit.

@asynccontextmanager
async def task_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Open a database session bound to the current event loop. Use this from
    inside Celery task `asyncio.run(...)` blocks instead of AsyncSessionLocal.

    Creates and disposes a one-shot engine per call so connections are never
    shared across event loops.
    """
    task_engine = create_async_engine(
        settings.async_database_url,
        echo=False,
        pool_pre_ping=True,
        future=True,
    )
    SessionFactory = async_sessionmaker(
        bind=task_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    try:
        async with SessionFactory() as session:
            yield session
    finally:
        await task_engine.dispose()
