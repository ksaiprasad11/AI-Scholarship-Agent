"""
Async SQLAlchemy engine and session factory.

Usage in a FastAPI route (via dependency injection):

    from app.database import get_db
    from sqlalchemy.ext.asyncio import AsyncSession

    async def my_route(db: AsyncSession = Depends(get_db)):
        ...
        
For background tasks, use:
    from app.database import SyncSessionLocal
    with SyncSessionLocal() as session:
        ...
"""

from __future__ import annotations

import os
from typing import AsyncGenerator

from sqlalchemy import event, text, create_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""
    pass


def _make_engine():
    settings = get_settings()
    db_url = settings.database_url

    # Ensure the directory for the SQLite file exists before connecting.
    if db_url.startswith("sqlite"):
        path_part = db_url.split("///", 1)[-1]
        if path_part and path_part not in (":memory:", ""):
            os.makedirs(os.path.dirname(os.path.abspath(path_part)), exist_ok=True)

    engine = create_async_engine(
        db_url,
        echo=False,
        future=True,
        connect_args={
            "check_same_thread": False,
            "timeout": 30,          # wait up to 30 s before raising OperationalError
        },
    )

    # Enable WAL (Write-Ahead Log) mode so background async tasks can read
    # while the HTTP session is writing, eliminating "database is locked" errors.
    if db_url.startswith("sqlite"):
        @event.listens_for(engine.sync_engine, "connect")
        def _set_wal(conn, _):
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")  # 30 s in milliseconds

    return engine


def _make_sync_engine():
    """Create a synchronous engine for background tasks (non-async code)."""
    settings = get_settings()
    db_url = settings.database_url
    
    # Convert async URL to sync URL for SQLite
    if db_url.startswith("sqlite+aiosqlite"):
        db_url = db_url.replace("sqlite+aiosqlite", "sqlite")
    
    # Ensure the directory for the SQLite file exists
    if db_url.startswith("sqlite"):
        path_part = db_url.split("///", 1)[-1]
        if path_part and path_part not in (":memory:", ""):
            os.makedirs(os.path.dirname(os.path.abspath(path_part)), exist_ok=True)
    
    engine = create_engine(
        db_url,
        echo=False,
        connect_args={
            "check_same_thread": False,
            "timeout": 30,
        },
    )
    
    # Enable WAL for SQLite
    if db_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_wal(conn, _):
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")
    
    return engine


engine = _make_engine()
sync_engine = _make_sync_engine()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create all tables defined via the ORM (used on first startup)."""
    import app.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
