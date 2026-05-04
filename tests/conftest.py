@pytest.fixture
def mock_adk(monkeypatch):
    from app.srop.pipeline import PipelineResult
    from app.db.models import AgentTrace
    import uuid
    import time

    async def mock_run(session_id: str, user_message: str, db):
        trace_id = str(uuid.uuid4())

        # Simulate knowledge routing
        if "rotate" in user_message.lower():
            routed_to = "knowledge"
            reply = "Rotate deploy key using settings [chunk_123]"
            chunk_ids = ["chunk_123"]

        else:
            routed_to = "account"
            reply = "Your plan is pro"
            chunk_ids = []

        # IMPORTANT: insert trace into DB (required for test)
        trace = AgentTrace(
            trace_id=trace_id,
            session_id=session_id,
            routed_to=routed_to,
            tool_calls=[{"tool_name": "mock_tool", "args": {}}],
            retrieved_chunk_ids=chunk_ids,
            latency_ms=10,
        )

        db.add(trace)
        await db.commit()

        return PipelineResult(
            content=reply,
            routed_to=routed_to,
            trace_id=trace_id,
        )

    monkeypatch.setattr("app.srop.pipeline.run", mock_run)

    yield

