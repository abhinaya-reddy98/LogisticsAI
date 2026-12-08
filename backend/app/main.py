"""LogisticsAI FastAPI application."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .config import settings
from .database import init_db
from .routers import ai, auth, dashboard, shipments

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("logisticsai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_security()
    init_db()
    if settings.gemini_configured:
        log.info("Gemini configured (model=%s)", settings.GEMINI_MODEL)
    else:
        log.warning("GEMINI_API_KEY not set: AI analysis will use the rule-based fallback.")
    yield


app = FastAPI(
    title="LogisticsAI API",
    description="Intelligent shipment tracking & disruption management. "
                "Shipment `status` is carrier-confirmed data; `risk_level` and AI analyses are predictions.",
    version="1.0.0", lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(IntegrityError)
async def integrity_handler(request: Request, exc: IntegrityError):
    log.warning("Integrity error: %s", exc.orig)
    return JSONResponse(status_code=409, content={"detail": "The change conflicts with existing data."})


@app.exception_handler(SQLAlchemyError)
async def db_handler(request: Request, exc: SQLAlchemyError):
    log.error("Database error: %s", exc)
    return JSONResponse(status_code=503, content={
        "detail": "Database error. Check that MySQL is running and the backend can connect to it."})


for r in (auth.router, shipments.router, dashboard.router, ai.router):
    app.include_router(r)


@app.get("/api/health", tags=["System"])
def health():
    return {"status": "ok", "gemini_configured": settings.gemini_configured}
