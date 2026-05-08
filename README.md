# Helix SROP 

## Setup

```bash
git clone https://github.com/adityakanamadi281/Helix-Stateful-RAG-Orchestration-Pipeline.git 
cd Helix-Stateful-RAG-Orchestration-Pipeline

uv sync
cp .env.example .env  # fill in GOOGLE_API_KEY
uv run python -m app.rag.ingest --path docs/
uv run uvicorn app.main:app --reload
```

## Running with Docker

You can easily run the application using Docker Compose. Ensure you have copied `.env.example` to `.env` and filled in your `GOOGLE_API_KEY`.

1. **Build and start the container:**
```bash
docker-compose up --build
```
This will start the application on port `8000` and automatically mount your `chroma_db` and SQLite database (`helix_srop.db`) so your data persists.

2. **Stop the container:**
Use `Ctrl+C` in the terminal, or run:
```bash
docker-compose down
```

## Quick Test

```bash
SESSION=$(curl -s -X POST localhost:8000/v1/sessions \
  -H "Content-Type: application/json" \
  -d '{"user_id": "u_demo", "plan_tier": "pro"}' | jq -r .session_id)

curl -s -X POST localhost:8000/v1/chat/$SESSION \
  -H "Content-Type: application/json" \
  -d '{"content": "How do I rotate a deploy key?"}' | jq .
```

## Architecture

```text
       [ User ]
          │
      [ FastAPI ] ── (SQLAlchemy / SQLite) ── [ helix_srop.db ]
          │
    [ Pipeline ] ── (ChromaDB) ── [ docs/ ]
          │
  [ Orchestrator ] ── (Google ADK)
    ├── [ Knowledge Agent ] ── [ search_docs ]
    ├── [ Account Agent ] ── [ account_tools ]
    └── [ Escalation Agent ] ── [ create_ticket ]
```

## Design Decisions

### State persistence (which pattern and why)
I used **Pattern 3** from the ADK guide because it is the most efficient for managing custom session metadata. By persisting `SessionState` in SQLite and passing it as a `state_delta` to the ADK runner, agents can access critical user context (like `plan_tier` and `open_ticket_ids`) via `ReadonlyContext` without needing the full message history to be re-parsed for every turn. This allows agents to seamlessly reference tickets created during the session.

### Chunking strategy
I used **fixed-size chunking** (512 characters with a 64-character overlap) because it provides consistent granularity for technical documentation. The overlap ensures that context spanning across chunk boundaries is preserved, which is vital for the Knowledge Specialist to provide accurate citations.

### Vector store choice
I chose **Chroma** because it offers a simple, serverless persistence model via `PersistentClient`. It is lightweight and integrates seamlessly with the Python-based RAG pipeline without requiring external infrastructure setup during development.

## Known Limitations

- **API Rate Limits**: The project uses the Gemini free tier, which has strict rate limits (20 requests/day for some models).
- **Basic Reranking**: The current reranker uses simple keyword overlap. A neural cross-encoder would provide more accurate results.
- **Tool Serialization**: Some tools currently return raw dataclasses which require manual serialization to avoid JSON errors in certain ADK versions.

## Extensions Completed

- [x] E1: Idempotency (Implemented via `X-Idempotency-Key` header and DB tracking)
- [x] E2: Escalation agent (Specialist agent for ticket creation)
- [x] E3: Streaming SSE (Streaming support in `pipeline.py` and `routes_chat.py`)
- [x] E4: Reranking (Keyword-overlap reranking in `search_docs`)
- [x] E5: Guardrails (PII redaction and out-of-scope query detection)
- [x] E6: Docker (Containerized application with `docker-compose`)
- [x] E7: Eval harness (Automated routing accuracy testing)
- [x] E8: Trace enhancements (Structured `TraceResponse` including `latency_ms` and `tool_calls`)
- [x] E9: State expansion (Tracking `open_ticket_ids` across turns for better escalation handling)
- [x] Tests: Enabled and fixed retriever component tests

