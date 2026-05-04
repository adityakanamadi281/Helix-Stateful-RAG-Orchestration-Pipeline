from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
import uuid

from app.db.models import User, Session
from app.db.session import get_db
from app.srop.state import SessionState

router = APIRouter(tags=["sessions"])


class CreateSessionRequest(BaseModel):
    user_id: str
    plan_tier: str = "free"


class CreateSessionResponse(BaseModel):
    session_id: str
    user_id: str


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(body: CreateSessionRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.user_id == body.user_id))
    user = result.scalar_one_or_none()

    if not user:
        user = User(user_id=body.user_id, plan_tier=body.plan_tier)
        db.add(user)

    state = SessionState(user_id=body.user_id, plan_tier=body.plan_tier)

    session_id = str(uuid.uuid4())

    session = Session(
        session_id=session_id,
        user_id=body.user_id,
        state=state.to_db_dict(),
    )

    db.add(session)
    await db.commit()

    return CreateSessionResponse(session_id=session_id, user_id=body.user_id)
