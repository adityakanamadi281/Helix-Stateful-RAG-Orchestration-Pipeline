from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import AgentTrace
from app.db.session import get_db
from app.api.errors import TraceNotFoundError

router = APIRouter(tags=["traces"])


class TraceResponse(BaseModel):
    session_id: str
    routed_to: str
    retrieved_chunk_ids: list[str]
    trace_id: str
    tool_calls: list[dict]
    latency_ms: int

    model_config = {"from_attributes": True}


@router.get("/traces/{trace_id}", response_model=TraceResponse)
async def get_trace(trace_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AgentTrace).where(AgentTrace.trace_id == trace_id)
    )
    trace = result.scalar_one_or_none()

    if not trace:
        raise TraceNotFoundError()

    return TraceResponse(
        session_id=trace.session_id,
        routed_to=trace.routed_to,
        retrieved_chunk_ids=trace.retrieved_chunk_ids,
        trace_id=trace.trace_id,
        tool_calls=trace.tool_calls,
        latency_ms=trace.latency_ms,
    )
