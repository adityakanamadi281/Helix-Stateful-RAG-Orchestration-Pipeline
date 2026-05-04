"""
Request-scoped context for sharing the DB session with ADK tools.

Usage in pipeline:
    from app.db.context import db_context
    db_context.set(db)      # before running ADK
    ...
    db_context.set(None)    # cleanup after

Usage in tools:
    from app.db.context import get_db_from_context
    db = get_db_from_context()
"""
from contextvars import ContextVar
from sqlalchemy.ext.asyncio import AsyncSession

db_context: ContextVar[AsyncSession | None] = ContextVar("db_context", default=None)


def get_db_from_context() -> AsyncSession | None:
    return db_context.get()
