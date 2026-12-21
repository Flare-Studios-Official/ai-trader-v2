from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import AppRuntime, build_router
from app.config import APP_VERSION, Settings
from app.logging_setup import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    configure_logging()

    app = FastAPI(
        title="AI Trader V2 Backend API",
        version=APP_VERSION,
        description=(
            "Paper-trading backend powered by the exact unmodified ApexPulse V13 Python brain. "
            "Real-money trading is permanently disabled. Scheduler interval locked to 7 seconds."
        ),
    )
    app.state.runtime = AppRuntime(cfg)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Admin-Token", "X-Request-Id"],
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:16]
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)}
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": detail.get("code", f"HTTP_{exc.status_code}"),
                "message": detail.get("message", "Request failed"),
                "status": exc.status_code,
                "requestId": request.headers.get("X-Request-Id"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.get("/")
    async def root():
        return {
            "service": "AI Trader V2 Backend",
            "version": APP_VERSION,
            "paperTradingOnly": True,
            "realTradingEnabled": False,
            "schedulerIntervalSeconds": cfg.scheduler_interval_seconds,
            "docs": "/docs",
        }

    app.include_router(build_router())
    return app


app = create_app()
