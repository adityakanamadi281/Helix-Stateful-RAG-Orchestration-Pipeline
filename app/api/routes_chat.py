"""
POST /v1/chat/{session_id} — send a user message, get assistant reply.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.srop import pipeline

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    content: str


class ChatResponse(BaseModel):
    reply: str
    routed_to: str  
    trace_id: str


from fastapi import Header, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from app.db.models import IdempotencyKey

@router.post("/chat/{session_id}", response_model=ChatResponse)
async def chat(
    session_id: str,
    body: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
):
    """
    Run one turn of the SROP pipeline.
    """
    # 1. Idempotency check
    if idempotency_key:
        existing = await db.execute(select(IdempotencyKey).where(IdempotencyKey.key == idempotency_key))
        record = existing.scalar_one_or_none()
        if record:
            return ChatResponse(**record.response)

    # 2. Check for streaming request
    if request.headers.get("accept") == "text/event-stream":
        async def event_generator():
            async for chunk in pipeline.run_stream(session_id, body.content, db):
                yield f"data: {chunk}\n\n"
        
        return StreamingResponse(event_generator(), media_type="text/event-stream")

    # 3. Standard run
    result = await pipeline.run(session_id, body.content, db)
    response = ChatResponse(reply=result.content, routed_to=result.routed_to, trace_id=result.trace_id)

    if idempotency_key:
        db.add(IdempotencyKey(key=idempotency_key, session_id=session_id, response=response.model_dump()))
        await db.commit()

    return response
