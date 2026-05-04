from contextlib import asynccontextmanager
import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import routes_sessions, routes_chat, routes_traces
from app.db.session import init_db
from app.obs.logging import configure_logging
from app.api.errors import HelixError, helix_error_handler

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    await init_db()
    yield


app = FastAPI(title="Helix SROP", version="0.1.0", lifespan=lifespan)

app.include_router(routes_sessions.router, prefix="/v1")
app.include_router(routes_chat.router, prefix="/v1")
app.include_router(routes_traces.router, prefix="/v1")


app.add_exception_handler(HelixError, helix_error_handler)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all: log full traceback and return structured JSON."""
    logger.error("Unhandled error: %s\n%s", exc, traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={
            "type": "https://docs.helix.example/errors/internal_error",
            "title": "INTERNAL_ERROR",
            "status": 500,
            "detail": str(exc),
        },
    )


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}
