"""Backward-compatible re-export shim for database session and metadata."""

from app.db.session import (
    Base,
    DATABASE_URL,
    SessionLocal,
    engine,
    get_db,
)

__all__ = [
    "Base",
    "DATABASE_URL",
    "SessionLocal",
    "engine",
    "get_db",
]
