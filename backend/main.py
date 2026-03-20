"""
StartupLens — FastAPI Application Entry Point.

Architecture: Modular Monolith (Phase 1)
Security controls: CORS, rate limiting, structured logging
"""

import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from config import get_settings
from routers import diligence, anchor, health
from utils.logger import setup_logger

settings = get_settings()

# ── Logging setup ─────────────────────────────────────────────────────────────
Path(settings.log_dir).mkdir(parents=True, exist_ok=True)
logger = setup_logger("startuplens.main", settings.log_dir)

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)


# ── Lifespan (startup / shutdown hooks) ───────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info({"event": "startup", "version": settings.app_version})
    yield
    logger.info({"event": "shutdown"})


# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered startup due diligence with transparent sourcing "
        "and Bitcoin-anchored provenance."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Rate limit error handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — restrict to known frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# ── Request audit logger (RISK-07) ────────────────────────────────────────────
@app.middleware("http")
async def audit_logger(request: Request, call_next):
    """Log every request/response for audit trail — RISK-07 compliance."""
    response = await call_next(request)
    logger.info({
        "event": "http_request",
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "client": request.client.host if request.client else "unknown",
    })
    return response


# ── Global exception handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error({
        "event": "unhandled_exception",
        "path": request.url.path,
        "error": str(exc),
    })
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An internal error occurred. Please try again.",
            }
        },
    )


# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health.router, prefix="/api/v1", tags=["Health"])
app.include_router(diligence.router, prefix="/api/v1", tags=["Due Diligence"])
app.include_router(anchor.router, prefix="/api/v1", tags=["Bitcoin Anchor"])


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
