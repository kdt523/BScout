"""
B Scout — Middleware
CORS, correlation ID injection, request timing.
"""
from __future__ import annotations

import time
import uuid
from typing import Callable

from fastapi import Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from core.logging import get_logger, set_correlation_id

logger = get_logger("middleware")


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """Inject a correlation ID into every request for distributed tracing."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        set_correlation_id(cid)

        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        response.headers["X-Correlation-ID"] = cid
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"

        logger.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            latency_ms=round(elapsed_ms, 1),
            correlation_id=cid,
        )
        return response


def setup_cors(app: ASGIApp, allowed_origins: list[str]) -> None:
    """Add CORS middleware to the FastAPI app."""
    app.add_middleware(  # type: ignore[attr-defined]
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID", "X-Response-Time-Ms", "Content-Disposition"],
    )
