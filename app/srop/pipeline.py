import uuid
import time
import re
import json
import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.db.models import Session, AgentTrace
from app.srop.state import SessionState
from app.api.errors import SessionNotFoundError, UpstreamTimeoutError, RateLimitedError
from app.agents.orchestrator import root_agent
from google.adk.models.google_llm import _ResourceExhaustedError

from google.adk.runners import InMemoryRunner
from google.genai import types
from app.settings import settings
from app.db.context import db_context

logger = logging.getLogger(__name__)


class PipelineResult:
    def __init__(self, content: str, routed_to: str, trace_id: str):
        self.content = content
        self.routed_to = routed_to
        self.trace_id = trace_id


from app.srop.guardrails import is_out_of_scope, redact_pii


def _extract_ticket_ids(text: str) -> list[str]:
    """Extract ticket IDs like TICK-XXXXXXXX from text."""
    return re.findall(r"TICK-[A-Z0-9]{8}", text)


# ── Retry-capable ADK call ───────────────────────────────────────────────────
@retry(
    retry=retry_if_exception_type(_ResourceExhaustedError),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    stop=stop_after_attempt(3),
    reraise=True,
)
async def _call_adk(runner, user_id, session_id, message, state_delta):
    """
    Consume the ADK runner stream with automatic retry on 429.
    Returns (reply, routed_to, tool_calls, chunk_ids).
    """
    response_stream = runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
        state_delta=state_delta,
    )

    reply = ""
    routed_to = "unknown"
    tool_calls = []
    chunk_ids = set()

    async for event in response_stream:
        # ---- TOOL CALLS ----
        for fc in event.get_function_calls():
            tool_name = fc.name
            tool_calls.append({
                "tool_name": tool_name,
                "args": fc.args,
                "result": None,
            })

            # Routing detection
            if "knowledge" in tool_name:
                routed_to = "knowledge"
            elif "account" in tool_name:
                routed_to = "account"
            elif "escalation" in tool_name:
                routed_to = "escalation"

        # ---- TOOL RESULTS ----
        for fr in event.get_function_responses():
            tool_name = fr.name
            output = fr.response

            if tool_calls:
                for tc in reversed(tool_calls):
                    if tc["tool_name"] == tool_name and tc["result"] is None:
                        tc["result"] = output
                        break

            # Extract chunk IDs from tool response text
            try:
                text = str(output)
                found_chunks = re.findall(r"chunk_[a-zA-Z0-9]+", text)
                if found_chunks:
                    chunk_ids.update(found_chunks)
            except Exception:
                pass

        # ---- FINAL RESPONSE ----
        if event.is_final_response():
            try:
                text_parts = [p.text for p in event.content.parts if p.text]
                if text_parts:
                    reply = "".join(text_parts).strip()
            except Exception:
                reply = str(getattr(event, "content", ""))

    return reply, routed_to, tool_calls, chunk_ids


# ── Main pipeline ────────────────────────────────────────────────────────────
async def run(session_id: str, user_message: str, db: AsyncSession):
    start = time.time()

    if is_out_of_scope(user_message):
        return PipelineResult(
            content="I can only help with Helix-related questions.",
            routed_to="guardrail",
            trace_id=str(uuid.uuid4()),
        )

    user_message = redact_pii(user_message)

    # -----------------------------
    # 1. Load session
    # -----------------------------
    result = await db.execute(
        select(Session).where(Session.session_id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise SessionNotFoundError()

    state = SessionState.from_db_dict(session.state)

    # -----------------------------
    # 2. Run ADK orchestrator (with retry)
    # -----------------------------
    runner = InMemoryRunner(agent=root_agent)
    runner.auto_create_session = True

    # Set DB session in context so tools can access it
    token = db_context.set(db)

    try:
        reply, routed_to, tool_calls, chunk_ids = await _call_adk(
            runner=runner,
            user_id=state.user_id,
            session_id=session_id,
            message=types.Content(
                role="user",
                parts=[types.Part(text=user_message)],
            ),
            state_delta=state.to_db_dict(),
        )
    except _ResourceExhaustedError as e:
        logger.warning("Rate limited after retries: %s", e)
        raise RateLimitedError(str(e))
    except asyncio.TimeoutError:
        raise UpstreamTimeoutError()
    finally:
        db_context.reset(token)

    # fallback
    if routed_to == "unknown":
        routed_to = "smalltalk"

    # Extract chunk IDs from tool_calls (backup)
    try:
        for tc in tool_calls:
            text = str(tc.get("result", ""))
            found = re.findall(r"chunk_[a-zA-Z0-9]+", text)
            chunk_ids.update(found)
            found_tickets = _extract_ticket_ids(text)
            for tid in found_tickets:
                if tid not in state.open_ticket_ids:
                    state.open_ticket_ids.append(tid)
    except Exception:
        pass

    # Extract ticket IDs from tool results
    try:
        for tc in tool_calls:
            tc_text = str(tc.get("result", ""))
            found_tickets = _extract_ticket_ids(tc_text)
            for tid in found_tickets:
                if tid not in state.open_ticket_ids:
                    state.open_ticket_ids.append(tid)
    except Exception:
        pass

    # -----------------------------
    # 3. Update state
    # -----------------------------
    state.turn_count += 1
    state.last_agent = routed_to
    session.state = state.to_db_dict()

    # -----------------------------
    # 4. Save trace
    # -----------------------------
    trace_id = str(uuid.uuid4())

    trace = AgentTrace(
        trace_id=trace_id,
        session_id=session_id,
        routed_to=routed_to,
        tool_calls=tool_calls,
        retrieved_chunk_ids=list(chunk_ids),
        latency_ms=int((time.time() - start) * 1000),
    )

    db.add(trace)
    await db.commit()

    # -----------------------------
    # 5. Return
    # -----------------------------
    return PipelineResult(
        content=reply,
        routed_to=routed_to,
        trace_id=trace_id,
    )


# ── Streaming pipeline ───────────────────────────────────────────────────────
async def run_stream(session_id: str, user_message: str, db: AsyncSession):
    """
    Streaming version of the pipeline.
    Yields JSON-serialized SSE events.
    """
    start = time.time()

    if is_out_of_scope(user_message):
        yield json.dumps({"type": "text", "content": "I can only help with Helix-related questions."})
        yield json.dumps({"type": "final", "routed_to": "guardrail"})
        return

    user_message = redact_pii(user_message)

    result = await db.execute(select(Session).where(Session.session_id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        yield json.dumps({"type": "error", "content": "Session not found"})
        return

    state = SessionState.from_db_dict(session.state)
    runner = InMemoryRunner(agent=root_agent)
    runner.auto_create_session = True

    # Set DB session in context so tools can access it
    token = db_context.set(db)

    response_stream = runner.run_async(
        user_id=state.user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=user_message)]),
        state_delta=state.to_db_dict(),
    )

    reply = ""
    routed_to = "unknown"
    tool_calls = []
    chunk_ids = set()

    try:
        async for event in response_stream:
            # Yield partial text
            if event.content and event.content.parts:
                parts_text = "".join([p.text for p in event.content.parts if p.text])
                if parts_text:
                    reply += parts_text
                    yield json.dumps({"type": "text", "content": parts_text})

            # Detect tools
            for fc in event.get_function_calls():
                tool_calls.append({"tool_name": fc.name, "args": fc.args, "result": None})
                if "knowledge" in fc.name: routed_to = "knowledge"
                elif "account" in fc.name: routed_to = "account"
                elif "escalation" in fc.name: routed_to = "escalation"

            for fr in event.get_function_responses():
                for tc in reversed(tool_calls):
                    if tc["tool_name"] == fr.name and tc["result"] is None:
                        tc["result"] = fr.response
                        break
                # Extract chunks
                text = str(fr.response)
                chunk_ids.update(re.findall(r"chunk_[a-zA-Z0-9]+", text))

    except Exception as e:
        yield json.dumps({"type": "error", "content": str(e)})
        return
    finally:
        db_context.reset(token)

    if routed_to == "unknown": routed_to = "smalltalk"

    # Extract ticket IDs from tool results
    try:
        for tc in tool_calls:
            text = str(tc.get("result", ""))
            found_tickets = _extract_ticket_ids(text)
            for tid in found_tickets:
                if tid not in state.open_ticket_ids:
                    state.open_ticket_ids.append(tid)
    except Exception:
        pass

    state.turn_count += 1
    state.last_agent = routed_to
    session.state = state.to_db_dict()

    trace_id = str(uuid.uuid4())
    trace = AgentTrace(
        trace_id=trace_id, session_id=session_id, routed_to=routed_to,
        tool_calls=tool_calls, retrieved_chunk_ids=list(chunk_ids),
        latency_ms=int((time.time() - start) * 1000),
    )
    db.add(trace)
    await db.commit()

    yield json.dumps({
        "type": "final",
        "content": reply,
        "routed_to": routed_to,
        "trace_id": trace_id
    })
