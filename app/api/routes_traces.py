from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import AgentTrace
from app.db.session import get_db
from app.api.errors import TraceNotFoundError

router = APIRouter(tags=["traces"])


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AgentTrace).where(AgentTrace.trace_id == trace_id)
    )
    trace = result.scalar_one_or_none()

    if not trace:
        raise TraceNotFoundError()

    return trace
